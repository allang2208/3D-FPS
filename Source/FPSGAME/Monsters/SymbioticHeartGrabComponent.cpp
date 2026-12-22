#include "SymbioticHeartGrabComponent.h"

#include "SymbioticHeartAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/FPSTraversalComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Skills/MagicOcclusion.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr float SymbioticGrabDrainTickTimes[] = { 0.45f, 0.85f, 1.25f, 1.65f, 2.05f };
constexpr int32 SymbioticGrabDrainTickCount = UE_ARRAY_COUNT(SymbioticGrabDrainTickTimes);
const FName SymbioticGrabAnchorSocket(TEXT("grab_anchor"));
const FName SymbioticHeartCoreSocket(TEXT("heart_core"));
const FName SymbioticParryImmuneTag(TEXT("ParryImmune"));
constexpr const TCHAR* SymbioticGrabAttackSfxPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Audio/S_SymbioticHeart_GrabAttack.S_SymbioticHeart_GrabAttack");

USoundAttenuation* GetGrabAudioAttenuation()
{
	static TStrongObjectPtr<USoundAttenuation> Atten;
	if (!Atten.IsValid())
	{
		USoundAttenuation* NewA = NewObject<USoundAttenuation>(GetTransientPackage());
		NewA->Attenuation.bAttenuate = true;
		NewA->Attenuation.bSpatialize = true;
		NewA->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		NewA->Attenuation.AttenuationShapeExtents = FVector(340.f, 0.f, 0.f);
		NewA->Attenuation.FalloffDistance = 2600.f;
		Atten.Reset(NewA);
	}
	return Atten.Get();
}
}

// ============================================================================
// USymbioticHeartGrabVictimComponent (Replicated Held Victim Restraint)
// ============================================================================

USymbioticHeartGrabVictimComponent::USymbioticHeartGrabVictimComponent()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	// Tick BEFORE CharacterMovement & Camera evaluation so both 1P and 3P read the exact settled position
	// of the SAME frame with ZERO 1-frame camera lag or SpringArm feedback oscillation!
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void USymbioticHeartGrabVictimComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(USymbioticHeartGrabVictimComponent, Captor);
	DOREPLIFETIME(USymbioticHeartGrabVictimComponent, bHeld);
}

USymbioticHeartGrabVictimComponent* USymbioticHeartGrabVictimComponent::GetOrAdd(ACharacter* Victim)
{
	if (!IsValid(Victim) || !Victim->HasAuthority())
	{
		return nullptr;
	}
	if (auto* Existing = Victim->FindComponentByClass<USymbioticHeartGrabVictimComponent>())
	{
		return Existing;
	}
	auto* Comp = NewObject<USymbioticHeartGrabVictimComponent>(Victim);
	Victim->AddInstanceComponent(Comp);
	Comp->RegisterComponent();
	return Comp;
}

bool USymbioticHeartGrabVictimComponent::IsGrabbed(const AActor* Victim)
{
	const auto* Comp = Victim ? Victim->FindComponentByClass<USymbioticHeartGrabVictimComponent>() : nullptr;
	return Comp && Comp->IsHeld();
}

bool USymbioticHeartGrabVictimComponent::IsHeldBy(const AActor* Candidate) const
{
	return bHeld && Candidate && static_cast<const AActor*>(Captor.Get()) == Candidate;
}

bool USymbioticHeartGrabVictimComponent::BeginHold(ACharacter* InCaptor)
{
	auto* Victim = Cast<ACharacter>(GetOwner());
	if (!IsValid(Victim) || !Victim->HasAuthority() || !IsValid(InCaptor) || bHeld)
	{
		return false;
	}
	Captor = InCaptor;
	bHeld = true;
	ApplyRestraint();
	Victim->ForceNetUpdate();
	return true;
}

void USymbioticHeartGrabVictimComponent::ReleaseHold(
	ACharacter* InCaptor,
	bool bLaunchForThrow,
	const FVector& LaunchVelocity,
	const FVector& ThrowDir2D)
{
	auto* Victim = Cast<ACharacter>(GetOwner());
	if (!IsValid(Victim) || !Victim->HasAuthority())
	{
		return;
	}
	if (InCaptor && Captor.IsValid() && Captor.Get() != InCaptor)
	{
		return;
	}

	Captor = nullptr;
	bHeld = false;
	ClearRestraint();

	if (bLaunchForThrow)
	{
		if (auto* Health = Victim->FindComponentByClass<UFPSCombatHealthComponent>(); !Health || !Health->IsDead())
		{
			Victim->LaunchCharacter(LaunchVelocity, /*bXYOverride=*/true, /*bZOverride=*/true);
			if (UPlayerKnockdownComponent* Knockdown = UPlayerKnockdownComponent::GetOrCreate(Victim))
			{
				const FVector SafeDir = ThrowDir2D.GetSafeNormal2D();
				if (!SafeDir.IsNearlyZero())
				{
					// Auto-commit landing on Authority so Boss grab throw ALWAYS transitions seamlessly into
					// ground back-slam + full 1P & 3P get-up animation upon floor touchdown!
					if (!Knockdown->BeginBuckOff(SafeDir, /*bAutoCommitLandingOnAuthority=*/true))
					{
						Knockdown->Apply();
					}
				}
				else
				{
					Knockdown->Apply();
				}
			}
		}
	}

	Victim->ForceNetUpdate();
}

void USymbioticHeartGrabVictimComponent::OnRep_HeldState()
{
	if (bHeld && Captor.IsValid())
	{
		ApplyRestraint();
	}
	else
	{
		ClearRestraint();
	}
}

void USymbioticHeartGrabVictimComponent::ApplyRestraint()
{
	auto* Victim = Cast<ACharacter>(GetOwner());
	if (!IsValid(Victim) || bAppliedLocalRestraint)
	{
		return;
	}
	bAppliedLocalRestraint = true;

	if (auto* Traversal = Victim->FindComponentByClass<UFPSTraversalComponent>())
	{
		Traversal->Cancel();
	}
	if (auto* FPSMove = Cast<UFPSCharacterMovementComponent>(Victim->GetCharacterMovement()))
	{
		FPSMove->CancelDodge();
	}
	if (auto* FPSChar = Cast<AFPSGAMECharacter>(Victim))
	{
		FPSChar->InterruptActionsForPriority(!Victim->IsLocallyControlled());
	}
	if (Victim->bIsCrouched && (Victim->HasAuthority() || Victim->IsLocallyControlled()))
	{
		Victim->UnCrouch();
	}

	Victim->StopJumping();
	Victim->ConsumeMovementInputVector();
	HoldElapsed = 0.f;
	if (UCharacterMovementComponent* Move = Victim->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		// MOVE_None halts all movement-component gravity/velocity/network fighting during the lifted hold!
		Move->SetMovementMode(MOVE_None);
		Move->AddTickPrerequisiteComponent(this);
	}
	// CRITICAL ANTI-JITTER FIX: Ignore Boss <-> Victim capsule collision while held between the Boss's hands!
	// Without this, Boss (R=72) & Victim (R=34) overlap at grab_anchor and Chaos depenetration shakes both violently!
	if (ACharacter* Boss = Captor.Get(); IsValid(Boss))
	{
		IgnoredCaptor = Boss;
		Victim->MoveIgnoreActorAdd(Boss);
		Boss->MoveIgnoreActorAdd(Victim);
	}
	if (UCapsuleComponent* Cap = Victim->GetCapsuleComponent(); Cap && !bOverrodePawnCollision)
	{
		SavedPawnCollisionResponse = Cap->GetCollisionResponseToChannel(ECC_Pawn);
		if (auto* ContactSub = Victim->GetWorld() ? Victim->GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
		{
			ContactSub->AcquirePassthroughLease(Victim, TEXT("SymbioticGrab"), 12.0f, /*bIgnoreAllPawns=*/true);
		}
		else
		{
			Cap->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		}
		bOverrodePawnCollision = true;
	}
	if (auto* PC = Cast<APlayerController>(Victim->GetController()))
	{
		if (!LockedPC.IsValid())
		{
			LockedPC = PC;
			PC->SetIgnoreMoveInput(true);
			PC->SetIgnoreLookInput(true);
		}
	}
	SetComponentTickEnabled(true);
}

void USymbioticHeartGrabVictimComponent::ClearRestraint()
{
	if (LockedPC.IsValid())
	{
		LockedPC->SetIgnoreMoveInput(false);
		LockedPC->SetIgnoreLookInput(false);
		LockedPC = nullptr;
	}
	if (auto* Victim = Cast<ACharacter>(GetOwner()); IsValid(Victim))
	{
		if (ACharacter* Boss = IgnoredCaptor.Get(); IsValid(Boss))
		{
			Victim->MoveIgnoreActorRemove(Boss);
			Boss->MoveIgnoreActorRemove(Victim);
		}
		IgnoredCaptor = nullptr;
		if (bOverrodePawnCollision)
		{
			if (auto* ContactSub = Victim->GetWorld() ? Victim->GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
			{
				ContactSub->ReleasePassthroughLease(Victim, TEXT("SymbioticGrab"));
			}
			else if (UCapsuleComponent* Cap = Victim->GetCapsuleComponent())
			{
				Cap->SetCollisionResponseToChannel(ECC_Pawn, SavedPawnCollisionResponse);
			}
			bOverrodePawnCollision = false;
		}
		if (bAppliedLocalRestraint)
		{
			if (UCharacterMovementComponent* Move = Victim->GetCharacterMovement())
			{
				Move->RemoveTickPrerequisiteComponent(this);
				if (Move->MovementMode == MOVE_None || Move->MovementMode == MOVE_Flying)
				{
					Move->SetMovementMode(MOVE_Falling);
				}
			}
		}
	}
	HoldElapsed = 0.f;
	bAppliedLocalRestraint = false;
	SetComponentTickEnabled(false);
}

FVector USymbioticHeartGrabVictimComponent::ComputeSmoothHoldLocationWorld() const
{
	// Smooth analytical Boss-root lift curve matching `A_SymbioticHeart_GrabHoldThrow`'s exact `grab_anchor` trajectory!
	// Avoids TG_PostPhysics skeletal bone 1-frame lag and removes 100% of micro-vibration from the victim's camera!
	const ACharacter* Boss = Captor.Get();
	if (!IsValid(Boss))
	{
		return FVector::ZeroVector;
	}
	const float BossHalfH = Boss->GetCapsuleComponent() ? Boss->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 132.f;
	const FVector BossFloor = Boss->GetActorLocation() - FVector(0.f, 0.f, BossHalfH);
	const FVector BossFwd = Boss->GetActorForwardVector().GetSafeNormal2D();

	const float U = FMath::Clamp(HoldElapsed / 3.20f, 0.f, 1.f);
	float FwdCm = 104.f;
	float HeightCm = 138.f;
	if (U < 0.140f)
	{
		const float C = FMath::SmoothStep(0.f, 0.140f, U);
		FwdCm = FMath::Lerp(104.f, 100.f, C);
		HeightCm = FMath::Lerp(138.f, 144.f, C);
	}
	else if (U < 0.712f)
	{
		const float T = FMath::Clamp((U - 0.140f) / (0.712f - 0.140f), 0.f, 1.f);
		// Quintic smoothstep matching Blender s5(0.140, 0.712, u)!
		const float Lift = T * T * T * (T * (T * 6.f - 15.f) + 10.f);
		FwdCm = FMath::Lerp(100.f, 86.f, Lift);
		HeightCm = FMath::Lerp(144.f, 234.f, Lift);
	}
	else
	{
		const float W = FMath::SmoothStep(0.712f, 0.788f, U);
		FwdCm = FMath::Lerp(86.f, 68.f, W);
		HeightCm = FMath::Lerp(234.f, 240.f, W);
	}
	return BossFloor + BossFwd * FwdCm + FVector(0.f, 0.f, HeightCm);
}

FVector USymbioticHeartGrabVictimComponent::ComputeSteadyHeartAimWorld() const
{
	// Rock-steady Boss Actor-space Heart Center (dead-center on the exposed pulsing heart, 0.000 cm oscillation!)
	// Never aims at the 112 BPM animated `heart_core` bone so the camera stays crystal clear & jitter-free!
	const ACharacter* Boss = Captor.Get();
	if (!IsValid(Boss))
	{
		return FVector::ZeroVector;
	}
	const float BossHalfH = Boss->GetCapsuleComponent() ? Boss->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 132.f;
	const FVector BossFloor = Boss->GetActorLocation() - FVector(0.f, 0.f, BossHalfH);
	const FVector BossFwd = Boss->GetActorForwardVector().GetSafeNormal2D();
	return BossFloor + BossFwd * 24.f + FVector(0.f, 0.f, 152.f);
}

void USymbioticHeartGrabVictimComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	auto* Victim = Cast<ACharacter>(GetOwner());
	if (!IsValid(Victim) || !bHeld || !Captor.IsValid())
	{
		ClearRestraint();
		return;
	}

	const auto* BossHealth = Captor->FindComponentByClass<UFPSCombatHealthComponent>();
	const auto* BossCombat = Captor->FindComponentByClass<UMonsterCombatComponent>();
	if ((BossHealth && BossHealth->IsDead()) || (BossCombat && BossCombat->IsDead()))
	{
		if (Victim->HasAuthority())
		{
			ReleaseHold(Captor.Get(), false, FVector::ZeroVector, FVector::ZeroVector);
		}
		else
		{
			ClearRestraint();
		}
		return;
	}

	if (!Victim->HasAuthority() && !Victim->IsLocallyControlled())
	{
		return;
	}

	const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.05f);
	HoldElapsed += Dt;

	Victim->StopJumping();
	Victim->ConsumeMovementInputVector();
	if (UCharacterMovementComponent* Move = Victim->GetCharacterMovement())
	{
		Move->Velocity = FVector::ZeroVector;
	}

	// 1) Move victim cleanly along the analytical lift curve, clamped strictly against ECC_WorldStatic walls/ceilings!
	const FVector DesiredLoc = ComputeSmoothHoldLocationWorld();
	const FVector CurLoc = Victim->GetActorLocation();
	FVector NextLoc = FMath::VInterpTo(CurLoc, DesiredLoc, Dt, 12.f);
	if (UWorld* World = GetWorld())
	{
		const float CapR = Victim->GetCapsuleComponent() ? Victim->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
		const float CapH = Victim->GetCapsuleComponent() ? Victim->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
		FHitResult WallHit;
		FCollisionQueryParams QP(SCENE_QUERY_STAT(SymbioticGrabHoldClamp), false, Victim);
		QP.AddIgnoredActor(Captor.Get());
		if (World->SweepSingleByChannel(WallHit, CurLoc, NextLoc, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeCapsule(CapR, CapH), QP))
		{
			NextLoc = FMath::Lerp(CurLoc, NextLoc, FMath::Max(0.f, WallHit.Time - 0.02f));
		}
	}
	Victim->SetActorLocation(NextLoc, /*bSweep=*/false, nullptr, ETeleportType::TeleportPhysics);

	// 2) Lock camera smoothly onto rock-steady Boss Heart Center from Victim's own deterministic eye height
	//    (ZERO PlayerCameraManager SpringArm feedback loop, ZERO fighting bUseControllerRotationYaw!)
	const FVector HeartWorld = ComputeSteadyHeartAimWorld();
	const FVector EyeLoc = NextLoc + FVector(0.f, 0.f, Victim->BaseEyeHeight);
	const FVector EyeToHeart = (HeartWorld - EyeLoc).GetSafeNormal();
	if (!EyeToHeart.IsNearlyZero())
	{
		FRotator DesiredRot = EyeToHeart.Rotation();
		DesiredRot.Pitch = FMath::Clamp(FRotator::NormalizeAxis(DesiredRot.Pitch), -62.f, 55.f);
		DesiredRot.Roll = 0.f;

		if (Victim->IsLocallyControlled())
		{
			if (auto* PC = Cast<APlayerController>(Victim->GetController()))
			{
				const FRotator SmoothCtrl = FMath::RInterpTo(PC->GetControlRotation(), DesiredRot, Dt, 9.5f);
				PC->SetControlRotation(FRotator(SmoothCtrl.Pitch, SmoothCtrl.Yaw, 0.f));
			}
		}
		else
		{
			const float SmoothYaw = FMath::RInterpTo(FRotator(0.f, Victim->GetActorRotation().Yaw, 0.f), FRotator(0.f, DesiredRot.Yaw, 0.f), Dt, 10.f).Yaw;
			Victim->SetActorRotation(FRotator(0.f, SmoothYaw, 0.f));
		}
	}
}

void USymbioticHeartGrabVictimComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ClearRestraint();
	Super::EndPlay(EndPlayReason);
}

// ============================================================================
// USymbioticHeartGrabComponent (Boss Elden Ring Grab Controller)
// ============================================================================

USymbioticHeartGrabComponent::USymbioticHeartGrabComponent()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
}

void USymbioticHeartGrabComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(USymbioticHeartGrabComponent, Phase);
}

bool USymbioticHeartGrabComponent::IsOnCooldown() const
{
	const UWorld* World = GetWorld();
	return World && World->GetTimeSeconds() < CooldownEndsAt;
}

USymbioticHeartAnimInstance* USymbioticHeartGrabComponent::ResolveAnimInstance() const
{
	const ACharacter* Boss = Cast<ACharacter>(GetOwner());
	const USkeletalMeshComponent* Mesh = Boss ? Boss->GetMesh() : nullptr;
	return Mesh ? Cast<USymbioticHeartAnimInstance>(Mesh->GetAnimInstance()) : nullptr;
}

void USymbioticHeartGrabComponent::OnRep_Phase()
{
	SyncOwnerAnimForPhase(Phase);
}

void USymbioticHeartGrabComponent::PlayGrabStartAudioLocal()
{
	const UWorld* World = GetWorld();
	AActor* Owner = GetOwner();
	if (!World || !IsValid(Owner) || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	StopGrabAudioLocal();
	if (USoundBase* GrabSfx = LoadObject<USoundBase>(nullptr, SymbioticGrabAttackSfxPath))
	{
		ActiveGrabAudio = UGameplayStatics::SpawnSoundAttached(
			GrabSfx,
			Owner->GetRootComponent(),
			NAME_None,
			FVector(0.f, 0.f, 20.f),
			EAttachLocation::KeepRelativeOffset,
			true,
			1.38f,
			FMath::FRandRange(0.97f, 1.03f),
			0.f,
			GetGrabAudioAttenuation());
	}
}

void USymbioticHeartGrabComponent::StopGrabAudioLocal()
{
	if (UAudioComponent* AC = ActiveGrabAudio.Get(); IsValid(AC) && AC->IsPlaying())
	{
		AC->FadeOut(0.14f, 0.f);
	}
	ActiveGrabAudio = nullptr;
}

void USymbioticHeartGrabComponent::SyncOwnerAnimForPhase(ESymbioticHeartGrabPhase InPhase)
{
	USymbioticHeartAnimInstance* Anim = ResolveAnimInstance();
	switch (InPhase)
	{
	case ESymbioticHeartGrabPhase::Telegraph:
		if (Anim)
		{
			Anim->TriggerGrabCharge();
			Anim->SetGrabChargePhaseHint(1);
		}
		PlayGrabStartAudioLocal();
		break;
	case ESymbioticHeartGrabPhase::Charging:
		if (Anim) Anim->SetGrabChargePhaseHint(2);
		break;
	case ESymbioticHeartGrabPhase::Snatching:
		if (Anim) Anim->SetGrabChargePhaseHint(3);
		break;
	case ESymbioticHeartGrabPhase::Holding:
		if (Anim) Anim->EnterGrabHoldThrow();
		break;
	case ESymbioticHeartGrabPhase::Whiffing:
		if (Anim) Anim->EnterGrabWhiff();
		break;
	case ESymbioticHeartGrabPhase::None:
		if (Anim) Anim->CancelGrabToLocomotion();
		StopGrabAudioLocal();
		break;
	default:
		break;
	}
}

bool USymbioticHeartGrabComponent::CanGrabTarget(const APawn* Target, float MaxRangeCm, bool bIgnoreCooldown) const
{
	const ACharacter* Boss = Cast<ACharacter>(GetOwner());
	const UWorld* World = GetWorld();
	if (!IsValid(Boss) || !World || !IsValid(Target))
	{
		return false;
	}
	if (IsGrabActive() || (!bIgnoreCooldown && IsOnCooldown()))
	{
		return false;
	}
	if (!Target->IsPlayerControlled() || USymbioticHeartGrabVictimComponent::IsGrabbed(Target))
	{
		return false;
	}
	if (const auto* VHealth = Target->FindComponentByClass<UFPSCombatHealthComponent>(); VHealth && VHealth->IsDead())
	{
		return false;
	}
	if (const auto* Combat = Boss->FindComponentByClass<UMonsterCombatComponent>(); Combat && (Combat->IsDead() || Combat->IsControlled()))
	{
		return false;
	}
	const float Dist2D = FVector::Dist2D(Boss->GetActorLocation(), Target->GetActorLocation());
	const float DeltaZ = FMath::Abs(Boss->GetActorLocation().Z - Target->GetActorLocation().Z);
	if (Dist2D > MaxRangeCm || DeltaZ > 220.f)
	{
		return false;
	}
	// Clear line-of-sight guard at chest height (FloorZ + ~115 cm) so Boss never charges into pillars or clips ceilings!
	FHitResult LosHit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SymbioticGrabCanLOS), true);
	Params.AddIgnoredActor(Boss);
	Params.AddIgnoredActor(Target);
	if (World->LineTraceSingleByChannel(
		LosHit,
		Boss->GetActorLocation() + FVector(0.f, 0.f, -10.f),
		Target->GetActorLocation() + FVector(0.f, 0.f, 15.f),
		ECC_WorldStatic,
		Params))
	{
		return false;
	}
	return true;
}

void USymbioticHeartGrabComponent::SetPhaseAuthority(ESymbioticHeartGrabPhase NewPhase)
{
	Phase = NewPhase;
	PhaseElapsed = 0.f;
	SyncOwnerAnimForPhase(NewPhase);
	if (AActor* Owner = GetOwner())
	{
		Owner->ForceNetUpdate();
	}
}

bool USymbioticHeartGrabComponent::TryStartGrab(APawn* Target, bool bIgnoreCooldownForCombo, bool bBoostedStunCombo)
{
	ACharacter* Boss = Cast<ACharacter>(GetOwner());
	if (!IsValid(Boss) || !Boss->HasAuthority() || !IsValid(Target))
	{
		return false;
	}
	if (IsGrabActive() || (!bIgnoreCooldownForCombo && IsOnCooldown()))
	{
		return false;
	}
	if (const auto* BossHealth = Boss->FindComponentByClass<UFPSCombatHealthComponent>(); BossHealth && BossHealth->IsDead())
	{
		return false;
	}
	if (const auto* Combat = Boss->FindComponentByClass<UMonsterCombatComponent>(); Combat && (Combat->IsDead() || Combat->IsControlled()))
	{
		return false;
	}

	LockedTarget = Target;
	CapturedVictim = nullptr;
	EvadedByDodgeThisAttempt.Reset();
	bHeadingLockedForSnatch = false;
	bChargeBlockedByObstacle = false;
	bDodgedWarningLogged = false;
	bThrowReleased = false;
	ChargeTotalElapsed = 0.f;
	ChargeBlockedSeconds = 0.f;
	NextDrainTickIndex = 0;

	ActiveChargeSpeedCms = bBoostedStunCombo ? FMath::Max(ChargeSpeedCms, 1015.f) : ChargeSpeedCms;
	ActiveChargeMaxSeconds = bBoostedStunCombo ? FMath::Max(ChargeMaxSeconds, 0.92f) : ChargeMaxSeconds;

	const FVector LeadPt = MonsterSpellAim::InterceptPoint2D(
		Boss, Target, Boss->GetActorLocation(), ActiveChargeSpeedCms, TelegraphSeconds, 1100.f, 360.f, 0.85f);
	const FVector ToTgt = (LeadPt - Boss->GetActorLocation()).GetSafeNormal2D();
	LockedChargeDir = ToTgt.IsNearlyZero() ? Boss->GetActorForwardVector().GetSafeNormal2D() : ToTgt;

	// Strictly UNPARRIABLE throughout entire grab sequence!
	if (!Boss->Tags.Contains(SymbioticParryImmuneTag))
	{
		Boss->Tags.AddUnique(SymbioticParryImmuneTag);
		bAppliedParryImmuneTag = true;
	}

	if (UCharacterMovementComponent* Move = Boss->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}

	SetComponentTickEnabled(true);
	SetPhaseAuthority(ESymbioticHeartGrabPhase::Telegraph);
	return true;
}

void USymbioticHeartGrabComponent::CancelGrab(bool bResetAnimToLocomotion)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (!IsGrabActive())
	{
		return;
	}
	FinishAndCleanup(bResetAnimToLocomotion);
}

void USymbioticHeartGrabComponent::FinishAndCleanup(bool bResetAnimToLocomotion)
{
	ACharacter* Boss = Cast<ACharacter>(GetOwner());
	if (ACharacter* Victim = CapturedVictim.Get(); IsValid(Victim) && Boss && Boss->HasAuthority())
	{
		if (auto* HoldComp = Victim->FindComponentByClass<USymbioticHeartGrabVictimComponent>())
		{
			HoldComp->ReleaseHold(Boss, /*bLaunchForThrow=*/false, FVector::ZeroVector, FVector::ZeroVector);
		}
	}
	CapturedVictim = nullptr;
	LockedTarget = nullptr;

	if (Boss && bAppliedParryImmuneTag)
	{
		Boss->Tags.Remove(SymbioticParryImmuneTag);
		bAppliedParryImmuneTag = false;
	}
	if (const UWorld* World = GetWorld())
	{
		CooldownEndsAt = World->GetTimeSeconds() + CooldownSeconds;
	}

	const bool bHadPhase = (Phase != ESymbioticHeartGrabPhase::None);
	Phase = ESymbioticHeartGrabPhase::None;
	PhaseElapsed = 0.f;
	bChargeBlockedByObstacle = false;
	ChargeBlockedSeconds = 0.f;
	SetComponentTickEnabled(false);

	if (bHadPhase && bResetAnimToLocomotion)
	{
		SyncOwnerAnimForPhase(ESymbioticHeartGrabPhase::None);
	}
	if (Boss)
	{
		Boss->ForceNetUpdate();
	}
}

void USymbioticHeartGrabComponent::SteerTowardTarget(float DeltaTime, float TurnRateDegPerSec)
{
	ACharacter* Boss = Cast<ACharacter>(GetOwner());
	const APawn* Target = LockedTarget.Get();
	if (!IsValid(Boss) || !IsValid(Target))
	{
		return;
	}

	// Reuse FPSGAME MonsterSpellAim lead prediction (`InterceptPoint2D`) so the Boss anticipates strafing
	// players while preserving Elden Ring's late tracking cutoff right before the snatch clasp!
	const float RemWindup = (Phase == ESymbioticHeartGrabPhase::Telegraph)
		? FMath::Max(0.f, TelegraphSeconds - PhaseElapsed)
		: 0.f;
	const FVector AimPt = MonsterSpellAim::InterceptPoint2D(
		Boss, Target, Boss->GetActorLocation(), ActiveChargeSpeedCms, RemWindup, 1150.f, 340.f, 0.82f);
	const FVector ToTarget = (AimPt - Boss->GetActorLocation()).GetSafeNormal2D();
	if (ToTarget.IsNearlyZero())
	{
		return;
	}

	const float CurYaw = Boss->GetActorRotation().Yaw;
	const float DesiredYaw = ToTarget.Rotation().Yaw;
	const float DeltaYaw = FMath::FindDeltaAngleDegrees(CurYaw, DesiredYaw);
	const float MaxStep = TurnRateDegPerSec * DeltaTime;
	const float NewYaw = CurYaw + FMath::Clamp(DeltaYaw, -MaxStep, MaxStep);
	Boss->SetActorRotation(FRotator(0.f, NewYaw, 0.f));
	LockedChargeDir = FRotator(0.f, NewYaw, 0.f).Vector().GetSafeNormal2D();
}

bool USymbioticHeartGrabComponent::TryCaptureTargetInSnatchCone()
{
	ACharacter* Boss = Cast<ACharacter>(GetOwner());
	UWorld* World = GetWorld();
	if (!IsValid(Boss) || !World || !Boss->HasAuthority())
	{
		return false;
	}

	const FVector BossLoc = Boss->GetActorLocation();
	const FVector BossFwd = Boss->GetActorForwardVector().GetSafeNormal2D();
	const FVector SnatchCenter = BossLoc + BossFwd * SnatchForwardOffsetCm;

	auto TryLatchPawn = [&](APawn* Candidate) -> bool
	{
		ACharacter* Victim = Cast<ACharacter>(Candidate);
		if (!IsValid(Victim) || Victim == Boss || !Victim->IsPlayerControlled())
		{
			return false;
		}
		if (USymbioticHeartGrabVictimComponent::IsGrabbed(Victim))
		{
			return false;
		}

		// Fair forward grab cone check (ZERO behind-the-back vacuum!)
		const FVector VictimLoc = Victim->GetActorLocation();
		const FVector ToVictim2D = (VictimLoc - BossLoc).GetSafeNormal2D();
		if (FVector::DotProduct(BossFwd, ToVictim2D) < SnatchMinForwardDot)
		{
			return false;
		}
		const float DistXY = FVector::Dist2D(VictimLoc, SnatchCenter);
		const float DistZ = FMath::Abs(VictimLoc.Z - BossLoc.Z);
		if (DistXY > SnatchRadiusCm || DistZ > 145.f)
		{
			return false;
		}

		// Unobstructed chest + waist LOS guard via MagicOcclusion (cannot grab through pillars, crates, walls, or IceWalls!)
		FHitResult LosHit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(SymbioticGrabLOS), false, Boss);
		Params.AddIgnoredActor(Victim);
		const float BossHalfH = Boss->GetCapsuleComponent() ? Boss->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 120.f;
		const float VicHalfH = Victim->GetCapsuleComponent() ? Victim->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
		const FVector BossChest = BossLoc + FVector(0.f, 0.f, -10.f);
		const FVector VicChest = VictimLoc + FVector(0.f, 0.f, 15.f);
		const FVector BossWaist(BossLoc.X, BossLoc.Y, BossLoc.Z - BossHalfH + 55.f);
		const FVector VicWaist(VictimLoc.X, VictimLoc.Y, VictimLoc.Z - VicHalfH + 45.f);
		if (MagicOcclusion::TraceBlocker(World, BossChest, VicChest, Params, LosHit, Boss)
			|| MagicOcclusion::TraceBlocker(World, BossWaist, VicWaist, Params, LosHit, Boss))
		{
			return false;
		}

		// UNBLOCKABLE & UNPARRIABLE: completely bypasses shield/weapon guard!
		// ONLY negated by Dodge i-frames (`IsDodging()` / `IsInvulnerable()`) or hard control immunity!
		if (EvadedByDodgeThisAttempt.Contains(Victim))
		{
			return false;
		}
		const UFPSCombatHealthComponent* Health = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const AFPSGAMECharacter* FPSVictim = Cast<AFPSGAMECharacter>(Victim);
		if (!Health || Health->IsDead())
		{
			return false;
		}
		const bool bEvadedByDodge = Health->IsInvulnerable() || (FPSVictim && FPSVictim->IsDodging());
		if (bEvadedByDodge || CombatControl::IsImmune(Victim))
		{
			if (bEvadedByDodge)
			{
				// Elden Ring i-frame rule: dodging through the active snatch marks this victim immune for the
				// remainder of this grab attempt so they can never be unfairly re-caught at the tail end of the roll!
				EvadedByDodgeThisAttempt.Add(Victim);
				if (!bDodgedWarningLogged)
				{
					bDodgedWarningLogged = true;
					UE_LOG(LogTemp, Display, TEXT("[SymbioticHeartGrab] Victim=%s cleanly evaded grab via Dodge i-frames!"), *Victim->GetName());
				}
			}
			return false;
		}

		if (USymbioticHeartGrabVictimComponent* HoldComp = USymbioticHeartGrabVictimComponent::GetOrAdd(Victim))
		{
			if (HoldComp->BeginHold(Boss))
			{
				CapturedVictim = Victim;
				return true;
			}
		}
		return false;
	};

	// Check locked primary target first, then any other valid player directly inside the forward snatch cone
	if (TryLatchPawn(LockedTarget.Get()))
	{
		return true;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get())
		{
			if (APawn* P = PC->GetPawn(); P && P != LockedTarget.Get() && TryLatchPawn(P))
			{
				return true;
			}
		}
	}
	return false;
}

void USymbioticHeartGrabComponent::ApplyUnblockableMagicAndSanity(ACharacter* Victim, float RawMagicDamage, float SanityDrain)
{
	AActor* Boss = GetOwner();
	if (!IsValid(Victim) || !IsValid(Boss) || !Boss->HasAuthority())
	{
		return;
	}

	// Mitigate raw magic damage through victim's real `mdef` + `MagicVulnerabilityMultiplier` (synergy with Crystal Meteor!)
	// while bypassing shield/weapon block via UCombatDirectDamage!
	float FinalMagicDmg = RawMagicDamage;
	if (const UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Victim))
	{
		const double MDef = Model->Derived(TEXT("mdef"));
		FinalMagicDmg = static_cast<float>(CoreCombatFormula::Defense(RawMagicDamage, MDef, /*bMagic=*/true));
	}
	if (const UCombatStatusFormula* Status = Victim->FindComponentByClass<UCombatStatusFormula>())
	{
		FinalMagicDmg *= Status->MagicVulnerabilityMultiplier();
	}
	FinalMagicDmg = FMath::Max(1.f, FMath::RoundToFloat(FinalMagicDmg));

	UGameplayStatics::ApplyDamage(
		Victim,
		FinalMagicDmg,
		Boss->GetInstigatorController(),
		Boss,
		UCombatDirectDamage::StaticClass());

	if (SanityDrain > 0.f)
	{
		if (UFPSSurvivalComponent* Survival = Victim->FindComponentByClass<UFPSSurvivalComponent>())
		{
			Survival->ApplySanityDamage(SanityDrain, 1.f);
			Victim->ForceNetUpdate();
		}
	}
}

void USymbioticHeartGrabComponent::ExecuteForwardThrow()
{
	if (bThrowReleased)
	{
		return;
	}
	bThrowReleased = true;

	ACharacter* Boss = Cast<ACharacter>(GetOwner());
	ACharacter* Victim = CapturedVictim.Get();
	if (!IsValid(Boss) || !Boss->HasAuthority() || !IsValid(Victim))
	{
		return;
	}

	const FVector ThrowDir = Boss->GetActorForwardVector().GetSafeNormal2D();
	const FVector LaunchVel = ThrowDir * ThrowForwardSpeedCms + FVector(0.f, 0.f, ThrowUpSpeedCms);

	// Final throw burst magic damage + forced knockdown launch!
	ApplyUnblockableMagicAndSanity(Victim, ThrowImpactMagicDamage, 0.f);
	if (auto* HoldComp = Victim->FindComponentByClass<USymbioticHeartGrabVictimComponent>())
	{
		HoldComp->ReleaseHold(Boss, /*bLaunchForThrow=*/true, LaunchVel, ThrowDir);
	}
	CapturedVictim = nullptr;
}

void USymbioticHeartGrabComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	ACharacter* Boss = Cast<ACharacter>(GetOwner());
	if (!IsValid(Boss) || !Boss->HasAuthority() || Phase == ESymbioticHeartGrabPhase::None)
	{
		SetComponentTickEnabled(false);
		return;
	}

	// Safety abort if Boss dies or gets broken/stunned mid-grab -> immediately free victim cleanly!
	const UFPSCombatHealthComponent* BossHealth = Boss->FindComponentByClass<UFPSCombatHealthComponent>();
	const UMonsterCombatComponent* BossCombat = Boss->FindComponentByClass<UMonsterCombatComponent>();
	if ((BossHealth && BossHealth->IsDead()) || (BossCombat && (BossCombat->IsDead() || BossCombat->IsControlled())))
	{
		FinishAndCleanup(/*bResetAnimToLocomotion=*/false);
		return;
	}

	const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.05f);
	PhaseElapsed += Dt;

	switch (Phase)
	{
	case ESymbioticHeartGrabPhase::Telegraph:
	{
		// Continuous target lock-on throughout the 0.72 s wide-open claw telegraph
		SteerTowardTarget(Dt, TelegraphTurnRateDegPerSec);
		if (PhaseElapsed >= TelegraphSeconds)
		{
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Charging);
		}
		break;
	}

	case ESymbioticHeartGrabPhase::Charging:
	{
		ChargeTotalElapsed += Dt;
		const APawn* Target = LockedTarget.Get();
		const float DistToTgt = IsValid(Target) ? FVector::Dist2D(Boss->GetActorLocation(), Target->GetActorLocation()) : 9999.f;

		// Elden Ring Late Tracking Cutoff: continuously home onto lead-predicted target until close OR final 0.18 s commit,
		// then lock heading straight forward so a well-timed dodge cleanly evades the snatch!
		const bool bNearCutoff = (DistToTgt <= LateTrackingCutoffDistCm) || (ChargeTotalElapsed >= FMath::Max(0.15f, ActiveChargeMaxSeconds - 0.18f));
		if (bNearCutoff)
		{
			bHeadingLockedForSnatch = true;
		}
		if (!bHeadingLockedForSnatch)
		{
			SteerTowardTarget(Dt, ChargeTurnRateDegPerSec);
		}

		// High-speed predatory forward rush with safe swept movement & sloped cavern floor tracking
		const float RawChargeStep2D = ActiveChargeSpeedCms * Dt;
		float ChargeStep2D = RawChargeStep2D;
		if (IsValid(Target) && GetWorld())
		{
			if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
			{
				// Stop cleanly at surface touch (4 cm pad) so grab transitions cleanly into Snatching without body-clipping!
				ChargeStep2D = ContactSub->ClampMeleeLungeDelta(Boss, Target, LockedChargeDir, RawChargeStep2D, 4.f);
			}
		}
		if (RawChargeStep2D > 0.5f && ChargeStep2D < RawChargeStep2D * 0.25f)
		{
			// Reached exact contact envelope surface of the target -> transition directly into Snatching (never misclassify as wall block)!
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Snatching);
			break;
		}
		FVector StepDelta = LockedChargeDir * ChargeStep2D;
		if (UWorld* World = GetWorld())
		{
			const float HalfH = Boss->GetCapsuleComponent() ? Boss->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 120.f;
			const FVector ProbeXY = Boss->GetActorLocation() + StepDelta;
			FHitResult GroundHit;
			FCollisionQueryParams GParams(SCENE_QUERY_STAT(SymbioticGrabChargeGround), true);
			GParams.AddIgnoredActor(Boss);
			if (World->LineTraceSingleByChannel(GroundHit, ProbeXY + FVector(0.f, 0.f, 75.f), ProbeXY - FVector(0.f, 0.f, HalfH + 95.f), ECC_WorldStatic, GParams)
				&& GroundHit.ImpactNormal.Z >= 0.65f)
			{
				const float TargetZ = GroundHit.ImpactPoint.Z + HalfH;
				StepDelta.Z = FMath::Clamp(TargetZ - Boss->GetActorLocation().Z, -45.f * Dt * 10.f, 45.f * Dt * 10.f);
			}
		}
		const FVector PrevBossLoc = Boss->GetActorLocation();
		FHitResult MoveHit;
		Boss->AddActorWorldOffset(StepDelta, /*bSweep=*/true, &MoveHit);
		if (MoveHit.bBlockingHit)
		{
			if (MoveHit.GetActor() && MoveHit.GetActor()->IsA<ACharacter>())
			{
				SetPhaseAuthority(ESymbioticHeartGrabPhase::Snatching);
				break;
			}
			if (MoveHit.ImpactNormal.Z < 0.65f)
			{
				// Slammed into a solid wall/pillar/rock/IceWall — abort directly into Whiffing without grabbing through cover!
				bChargeBlockedByObstacle = true;
				SetPhaseAuthority(ESymbioticHeartGrabPhase::Whiffing);
				break;
			}
		}

		const float StepFwd = float(FVector::DotProduct(Boss->GetActorLocation() - PrevBossLoc, LockedChargeDir));
		ChargeBlockedSeconds = (StepFwd < FMath::Max(1.f, ActiveChargeSpeedCms * Dt * 0.08f))
			? (ChargeBlockedSeconds + Dt)
			: 0.f;
		if (ChargeBlockedSeconds >= 0.12f)
		{
			bChargeBlockedByObstacle = true;
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Whiffing);
			break;
		}

		if (DistToTgt <= SnatchTriggerProximityCm || ChargeTotalElapsed >= ActiveChargeMaxSeconds)
		{
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Snatching);
		}
		break;
	}

	case ESymbioticHeartGrabPhase::Snatching:
	{
		// Brief deceleration lunge during the 0.22 s active unblockable snatch window (< 0.40 s player dodge!)
		const float LungeFrac = FMath::Clamp(1.f - PhaseElapsed / FMath::Max(0.05f, ActiveSnatchWindowSeconds), 0.f, 1.f);
		float SnatchStep = ActiveChargeSpeedCms * 0.45f * LungeFrac * Dt;
		if (LockedTarget.IsValid() && GetWorld())
		{
			if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
			{
				SnatchStep = ContactSub->ClampMeleeLungeDelta(Boss, LockedTarget.Get(), LockedChargeDir, SnatchStep, 6.f);
			}
		}
		if (SnatchStep > 0.05f)
		{
			Boss->AddActorWorldOffset(LockedChargeDir * SnatchStep, /*bSweep=*/true);
		}

		if (TryCaptureTargetInSnatchCone())
		{
			NextDrainTickIndex = 0;
			bThrowReleased = false;
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Holding);
			break;
		}

		if (PhaseElapsed >= ActiveSnatchWindowSeconds)
		{
			// Clean miss / player dodged through i-frames -> Elden Ring 1.00 s punish window!
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Whiffing);
		}
		break;
	}

	case ESymbioticHeartGrabPhase::Holding:
	{
		ACharacter* Victim = CapturedVictim.Get();
		const UFPSCombatHealthComponent* VHealth = IsValid(Victim) ? Victim->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
		const bool bVictimTeleportedAway = IsValid(Victim) && FVector::Dist(Victim->GetActorLocation(), Boss->GetActorLocation()) > 450.f;
		if (!IsValid(Victim) || (VHealth && VHealth->IsDead()) || bVictimTeleportedAway)
		{
			// Victim died mid-torment -> immediately release corpse cleanly and finish animation
			if (IsValid(Victim))
			{
				if (auto* HoldComp = Victim->FindComponentByClass<USymbioticHeartGrabVictimComponent>())
				{
					HoldComp->ReleaseHold(Boss, false, FVector::ZeroVector, FVector::ZeroVector);
				}
			}
			CapturedVictim = nullptr;
			FinishAndCleanup(/*bResetAnimToLocomotion=*/true);
			break;
		}

		// Fire continuous unblockable Magic Damage + SAN drain ticks during the 2.00 s slow elevation
		while (NextDrainTickIndex < SymbioticGrabDrainTickCount && PhaseElapsed >= SymbioticGrabDrainTickTimes[NextDrainTickIndex])
		{
			++NextDrainTickIndex;
			ApplyUnblockableMagicAndSanity(Victim, MagicDamagePerDrainTick, SanityDrainPerTick);
		}

		if (PhaseElapsed >= ThrowReleaseTimeSeconds)
		{
			ExecuteForwardThrow();
			SetPhaseAuthority(ESymbioticHeartGrabPhase::Throwing);
		}
		break;
	}

	case ESymbioticHeartGrabPhase::Throwing:
	{
		const float ThrowFollowThrough = FMath::Max(0.25f, HoldThrowTotalSeconds - ThrowReleaseTimeSeconds);
		if (PhaseElapsed >= ThrowFollowThrough)
		{
			FinishAndCleanup(/*bResetAnimToLocomotion=*/true);
		}
		break;
	}

	case ESymbioticHeartGrabPhase::Whiffing:
	{
		// Slight decelerating stumble slide during first 0.25 s of whiff (suppressed when slammed into an obstacle!)
		if (!bChargeBlockedByObstacle && PhaseElapsed < 0.25f)
		{
			const float Slide = 1.f - (PhaseElapsed / 0.25f);
			float WhiffStep = 180.f * Slide * Dt;
			if (LockedTarget.IsValid() && GetWorld())
			{
				if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
				{
					WhiffStep = ContactSub->ClampMeleeLungeDelta(Boss, LockedTarget.Get(), LockedChargeDir, WhiffStep, 12.f);
				}
			}
			if (WhiffStep > 0.05f)
			{
				Boss->AddActorWorldOffset(LockedChargeDir * WhiffStep, /*bSweep=*/true);
			}
		}
		if (PhaseElapsed >= WhiffDurationSeconds)
		{
			FinishAndCleanup(/*bResetAnimToLocomotion=*/true);
		}
		break;
	}

	default:
		FinishAndCleanup(/*bResetAnimToLocomotion=*/true);
		break;
	}
}

void USymbioticHeartGrabComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	StopGrabAudioLocal();
	if (GetOwner() && GetOwner()->HasAuthority() && IsGrabActive())
	{
		FinishAndCleanup(/*bResetAnimToLocomotion=*/false);
	}
	Super::EndPlay(EndPlayReason);
}
