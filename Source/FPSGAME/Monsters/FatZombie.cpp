#include "FatZombie.h"
#include "FatZombieAnimInstance.h"
#include "MonsterCombatComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterRagdollPhysics.h"
#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/DamageEvents.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/BodyInstance.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

AFatZombie::AFatZombie(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    GetCapsuleComponent()->InitCapsuleSize(44.f, 86.f);
    Tags.Remove(TEXT("NurseZombie")); Tags.Add(TEXT("FatZombie"));
    // Development defaults; independently editable without changing the nurse.
    // 2026-12-30 V16.2 HedgeMaze balance audit (+50%~100% over MineCavern) + Base*Coeff refactor:
    MaxHealth = 480.f; AttackDamage = 44.f; MagicAttack = 36.f; WalkSpeed = 78.f;
    AnimationWalkSpeed = 78.f;
    WalkVariantReferenceSpeeds = { 77.5f, 65.8f, 78.2f };
    StepStrideDistanceCM = 64.f;
    StepSoundVolume = 0.56f;
    StepPitchMin = 0.80f;
    StepPitchMax = 0.90f;
    // The fitted scratch crosses the defender at .65-.78 s; at 1 s its
    // striking hand is already down in follow-through.
    AttackRange = 155.f; ContactTime = .65f; ContactEnd = .78f;
    RecoveryTime = 1.f; CorpseSeconds = 15.f; ExperienceReward = 380; Level = 8;
    // 韧性走类别×阶级基准表（MonsterCoreStats）；此处只保留表现参数。
    Combat->DizzyPlayRate = .8f;
}

void AFatZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFatZombie, ActiveWalkVariantIndex);
}

void AFatZombie::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    (void)bIncludeVisuals;
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/SK_FatZombie_Meshy.SK_FatZombie_Meshy")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Idle.A_FatZombie_Idle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Walk.A_FatZombie_Walk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Walk_B.A_FatZombie_Walk_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Walk_C.A_FatZombie_Walk_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Attack.A_FatZombie_Attack")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Death.A_FatZombie_Death")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Stagger.A_FatZombie_Stagger")));
}

void AFatZombie::EnsureAssetsLoaded()
{
    if (bFatZombieAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bFatZombieAssetsLoaded = true;
    if (UClass* AIClass = LoadClass<AAIController>(nullptr, TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")))
        AIControllerClass = AIClass;
    if (!VisualMesh) VisualMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/SK_FatZombie_Meshy.SK_FatZombie_Meshy"));
    if (!IdleClip) IdleClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Idle.A_FatZombie_Idle"));
    if (!WalkClip) WalkClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Walk.A_FatZombie_Walk"));
    if (WalkVariants.IsEmpty())
    {
        UAnimSequence* WalkA = WalkClip.Get();
        UAnimSequence* WalkB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Walk_B.A_FatZombie_Walk_B"));
        UAnimSequence* WalkC = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Walk_C.A_FatZombie_Walk_C"));
        if (WalkA) WalkVariants.Add(WalkA);
        if (WalkB) WalkVariants.Add(WalkB);
        if (WalkC) WalkVariants.Add(WalkC);
    }
    if (!AttackClip) AttackClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Attack.A_FatZombie_Attack"));
    if (!DeathClip) DeathClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Death.A_FatZombie_Death"));
    if (Combat && !Combat->HitClip)
        Combat->HitClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Stagger.A_FatZombie_Stagger"));
    AlignVisual();
}

void AFatZombie::PostInitializeComponents()
{
    EnsureAssetsLoaded();
    Super::PostInitializeComponents();
}

void AFatZombie::BeginPlay()
{
    EnsureAssetsLoaded();
    // Resolve the reaction before combat, not from the first parry callback.
    if (!Combat->HitClip)
        Combat->HitClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/FatZombieMeshy/Animations/A_FatZombie_Stagger.A_FatZombie_Stagger"));
    if (HasAuthority() && !WalkVariants.IsEmpty())
    {
        ActiveWalkVariantIndex = static_cast<uint8>(FMath::RandRange(0, WalkVariants.Num() - 1));
        NextWalkVariantSwitchSeconds = FMath::FRandRange(
            FMath::Max(2.f, WalkVariantSwitchMinSeconds),
            FMath::Max(WalkVariantSwitchMinSeconds + 0.5f, WalkVariantSwitchMaxSeconds));
    }
    Super::BeginPlay();
    UE_LOG(LogTemp, Display, TEXT("FAT_REACTION_READY clip=%s walks=%d speed=%.1f contact=%.3f..%.3f"),
        *GetNameSafe(Combat->HitClip.Get()), WalkVariants.Num(), WalkSpeed, ContactTime, ContactEnd);
}

void AFatZombie::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (State == ENurseState::Dead || bRagdollActive || (Knockdown && Knockdown->IsControlling()))
    {
        bChaseVisualIdle = false;
        ChaseElapsedSeconds = 0.f;
        VisualLowSpeedChaseSeconds = 0.f;
        WalkVariantSwitchTimer = 0.f;
        return;
    }

    if (State == ENurseState::Recovery)
    {
        ChaseElapsedSeconds = 0.f;
        VisualLowSpeedChaseSeconds = 0.f;
        WalkVariantSwitchTimer = 0.f;
        bChaseVisualIdle = false;
        // ANurseZombie::Tick switches Attack -> Recovery directly without calling SetState();
        // transition out of the finished attack follow-through into breathing Idle instead of freezing.
        if (auto* Animation = GetBlendedAnimation(); Animation && IdleClip && (!Animation->bLooping || Animation->ActiveClip != IdleClip))
        {
            FMonsterClipTransition Settings;
            Settings.bContinueOutgoingLoop = false;
            Settings.InitialPlayRate = 1.f;
            Animation->TransitionTo(IdleClip, true, false, FMath::Max(0.24f, AnimationBlendSeconds), Settings);
            Animation->SetLocomotionRate(1.f);
        }
        return;
    }

    if (State == ENurseState::Chase)
    {
        ChaseElapsedSeconds += DeltaSeconds;
        const float Speed2D = GetVelocity().Size2D();
        // Anti-treadmill hold: smoothly settle into heavy idle when genuinely stalled/blocked,
        // after a short chase-start grace window so initial acceleration from Idle never stutters.
        if (Speed2D < 10.f && ChaseElapsedSeconds >= 0.40f)
        {
            VisualLowSpeedChaseSeconds += DeltaSeconds;
            if (!bChaseVisualIdle && VisualLowSpeedChaseSeconds >= 0.25f)
            {
                bChaseVisualIdle = true;
                if (auto* Animation = GetBlendedAnimation(); Animation && IdleClip)
                {
                    FMonsterClipTransition Settings;
                    Settings.bContinueOutgoingLoop = true;
                    Settings.InitialPlayRate = 1.f;
                    Animation->TransitionTo(IdleClip, true, false, 0.24f, Settings);
                    Animation->SetLocomotionRate(1.f);
                }
            }
        }
        else if (Speed2D >= 20.f)
        {
            VisualLowSpeedChaseSeconds = 0.f;
            if (bChaseVisualIdle)
            {
                bChaseVisualIdle = false;
                if (HasAuthority() && WalkVariants.Num() > 1)
                {
                    ActiveWalkVariantIndex = PickNextWalkVariantIndex();
                    WalkVariantSwitchTimer = 0.f;
                    NextWalkVariantSwitchSeconds = FMath::FRandRange(
                        FMath::Max(2.f, WalkVariantSwitchMinSeconds),
                        FMath::Max(WalkVariantSwitchMinSeconds + 0.5f, WalkVariantSwitchMaxSeconds));
                    ForceNetUpdate();
                }
                TransitionToActiveWalk(0.24f, true);
            }
            else if (HasAuthority() && WalkVariants.Num() > 1)
            {
                // During prolonged chases, seamlessly rotate among the 3 phase-locked heavy walk styles.
                WalkVariantSwitchTimer += DeltaSeconds;
                if (WalkVariantSwitchTimer >= NextWalkVariantSwitchSeconds)
                {
                    WalkVariantSwitchTimer = 0.f;
                    NextWalkVariantSwitchSeconds = FMath::FRandRange(
                        FMath::Max(2.f, WalkVariantSwitchMinSeconds),
                        FMath::Max(WalkVariantSwitchMinSeconds + 0.5f, WalkVariantSwitchMaxSeconds));
                    ActiveWalkVariantIndex = PickNextWalkVariantIndex();
                    ForceNetUpdate();
                    TransitionToActiveWalk(0.36f, true);
                }
            }
        }
    }
    else
    {
        ChaseElapsedSeconds = 0.f;
        VisualLowSpeedChaseSeconds = 0.f;
        WalkVariantSwitchTimer = 0.f;
        bChaseVisualIdle = false;
    }
}

uint8 AFatZombie::PickNextWalkVariantIndex() const
{
    const int32 Count = WalkVariants.Num();
    if (Count <= 1) return 0;
    int32 Pick = FMath::RandRange(0, Count - 1);
    if (Pick == static_cast<int32>(ActiveWalkVariantIndex))
    {
        Pick = (Pick + 1 + FMath::RandRange(0, Count - 2)) % Count;
    }
    return static_cast<uint8>(Pick);
}

UAnimSequence* AFatZombie::GetActiveWalkClip() const
{
    if (WalkVariants.IsValidIndex(ActiveWalkVariantIndex) && WalkVariants[ActiveWalkVariantIndex])
    {
        return WalkVariants[ActiveWalkVariantIndex].Get();
    }
    for (const TObjectPtr<UAnimSequence>& Entry : WalkVariants)
    {
        if (Entry) return Entry.Get();
    }
    return WalkClip.Get();
}

float AFatZombie::GetActiveWalkReferenceSpeed() const
{
    if (WalkVariantReferenceSpeeds.IsValidIndex(ActiveWalkVariantIndex) && WalkVariantReferenceSpeeds[ActiveWalkVariantIndex] > 1.f)
    {
        return WalkVariantReferenceSpeeds[ActiveWalkVariantIndex];
    }
    return FMath::Max(1.f, AnimationWalkSpeed);
}

void AFatZombie::TransitionToActiveWalk(float BlendSeconds, bool bContinueOutgoingLoop)
{
    UAnimSequence* SelectedWalk = GetActiveWalkClip();
    if (!SelectedWalk) return;
    if (auto* Animation = GetBlendedAnimation())
    {
        const float SpeedRatio = GetVelocity().Size2D() / GetActiveWalkReferenceSpeed();
        const float TargetRate = FMath::Clamp(SpeedRatio > 0.05f ? SpeedRatio : (WalkSpeed / GetActiveWalkReferenceSpeed()), 0.25f, 1.80f);
        if (Animation->ActiveClip == SelectedWalk && Animation->bLooping)
        {
            Animation->SetLocomotionRate(TargetRate);
            return;
        }
        FMonsterClipTransition Settings;
        Settings.bContinueOutgoingLoop = bContinueOutgoingLoop;
        Settings.InitialPlayRate = TargetRate;
        // Phase-sync Walk A <-> Walk B <-> Walk C (all 3 cycles are authored with t=0 at Left Heel Strike)
        // so legs stay aligned through the crossfade with zero scissoring or mid-blend floating.
        if (Animation->ActiveClip && Animation->bLooping &&
            (WalkVariants.Contains(Animation->ActiveClip) || Animation->ActiveClip == WalkClip))
        {
            const float OutLen = Animation->ActiveClip->GetPlayLength();
            const float DstLen = SelectedWalk->GetPlayLength();
            if (OutLen > KINDA_SMALL_NUMBER && DstLen > KINDA_SMALL_NUMBER)
            {
                const float NormPhase = FMath::Fmod(FMath::Max(0.f, Animation->ClipTime) / OutLen, 1.f);
                Settings.StartTime = NormPhase * DstLen;
            }
        }
        Animation->TransitionTo(SelectedWalk, true, false, BlendSeconds, Settings);
        Animation->SetLocomotionRate(TargetRate);
    }
}

void AFatZombie::OnRep_ActiveWalkVariantIndex()
{
    EnsureAssetsLoaded();
    if (HasAuthority() || State != ENurseState::Chase || bChaseVisualIdle || bRagdollActive || (Knockdown && Knockdown->IsControlling()))
    {
        return;
    }
    TransitionToActiveWalk(0.36f, true);
}

void AFatZombie::AlignVisual()
{
    if (!VisualMesh) return;
    GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    const auto& Skeleton = VisualMesh->GetRefSkeleton();
    const int32 Head = Skeleton.FindBoneIndex(TEXT("Head"));
    const int32 Front = Skeleton.FindBoneIndex(TEXT("headfront"));
    if (Head != INDEX_NONE && Front != INDEX_NONE)
    {
        auto Position = [&Skeleton](int32 Bone)
        {
            FTransform Transform = Skeleton.GetRefBonePose()[Bone];
            for (int32 Parent = Skeleton.GetParentIndex(Bone); Parent != INDEX_NONE; Parent = Skeleton.GetParentIndex(Parent))
                Transform = Transform * Skeleton.GetRefBonePose()[Parent];
            return Transform.GetLocation();
        };
        const FVector Forward = (Position(Front) - Position(Head)).GetSafeNormal2D();
        if (!Forward.IsNearlyZero()) GetMesh()->SetRelativeRotation(FRotator(0, -Forward.Rotation().Yaw, 0));
    }
    const auto Bounds = VisualMesh->GetBounds();
    GetMesh()->SetRelativeLocation(FVector(0, 0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - (Bounds.Origin.Z - Bounds.BoxExtent.Z)));
}

void AFatZombie::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    EnsureAssetsLoaded();
    AlignVisual();
}

UFatZombieAnimInstance* AFatZombie::GetBlendedAnimation()
{
    if (!Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    return Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
}

void AFatZombie::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State == ENurseState::Chase)
    {
        bChaseVisualIdle = false;
        ChaseElapsedSeconds = 0.f;
        VisualLowSpeedChaseSeconds = 0.f;
        WalkVariantSwitchTimer = 0.f;
        if (HasAuthority() && WalkVariants.Num() > 1)
        {
            ActiveWalkVariantIndex = PickNextWalkVariantIndex();
            NextWalkVariantSwitchSeconds = FMath::FRandRange(
                FMath::Max(2.f, WalkVariantSwitchMinSeconds),
                FMath::Max(WalkVariantSwitchMinSeconds + 0.5f, WalkVariantSwitchMaxSeconds));
            ForceNetUpdate();
        }
        TransitionToActiveWalk(FMath::Max(0.24f, AnimationBlendSeconds), true);
        return;
    }

    bChaseVisualIdle = false;
    ChaseElapsedSeconds = 0.f;
    VisualLowSpeedChaseSeconds = 0.f;
    WalkVariantSwitchTimer = 0.f;

    if (auto* Animation = GetBlendedAnimation())
    {
        // Avoid redundant Recovery -> Idle crossfade reset when already looping Idle smoothly.
        if (bLoop && (State == ENurseState::Idle || State == ENurseState::Recovery) && Animation->bLooping && Animation->ActiveClip == IdleClip)
        {
            return;
        }
        FMonsterClipTransition Settings;
        // Keep outgoing Idle/Walk breathing/planting while raising arm into Attack instead of abruptly freezing mid-stride.
        Settings.bContinueOutgoingLoop = bLoop || (State == ENurseState::Attack);
        Settings.InitialPlayRate = 1.f;
        const float BlendSec = (State == ENurseState::Attack)
            ? FMath::Min(0.18f, AnimationBlendSeconds)
            : (bLoop ? FMath::Max(0.24f, AnimationBlendSeconds) : AnimationBlendSeconds);
        Animation->TransitionTo(Clip, bLoop, !bLoop, BlendSec, Settings);
    }
}

void AFatZombie::SetAttackAnimationTime(float Seconds)
{
    if (auto* Animation = GetBlendedAnimation()) Animation->SetCombatTime(Seconds);
}

void AFatZombie::SetWalkAnimationRate(float Rate)
{
    (void)Rate;
    if (bChaseVisualIdle) return;
    if (auto* Animation = GetBlendedAnimation())
    {
        const float MinRate = (ChaseElapsedSeconds < 0.35f) ? 0.45f : 0.30f;
        Animation->SetLocomotionRate(FMath::Clamp(GetVelocity().Size2D() / GetActiveWalkReferenceSpeed(), MinRate, 1.65f));
    }
}

float AFatZombie::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    const bool WasAlive = State != ENurseState::Dead;
    IncomingHitDirection = -GetActorForwardVector();
    if (Event.IsOfType(FPointDamageEvent::ClassID))
        IncomingHitDirection = static_cast<const FPointDamageEvent&>(Event).ShotDirection;
    else if (Causer)
        IncomingHitDirection = GetActorLocation() - Causer->GetActorLocation();
    // The inherited damage entry owns health, interruption, death and rewards.
    const float Applied = Super::TakeDamage(Damage, Event, EventInstigator, Causer);
    if (WasAlive && State == ENurseState::Dead && bLeaveDeathPus)
    {
        DeathPusAnchor = FTransform(FRotator(0, GetActorRotation().Yaw, 0),
            GetActorLocation()-FVector(0,0,GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
        // Visible residue starts with death; it does not wait for the animation
        // or the later ragdoll handoff. The alive-to-dead edge creates it once.
        SpawnDeathPus();
    }
    return Applied;
}

void AFatZombie::SpawnDeathPus()
{
    if (!HasAuthority() || State != ENurseState::Dead) return;
    if (auto* Pool = GetWorld()->SpawnActorDeferred<AFatZombiePusPool>(AFatZombiePusPool::StaticClass(),
        DeathPusAnchor, GetOwner(), this, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
    {
        FFatZombiePusSettings ScaledPus = DeathPus;
        ScaledPus.Damage = FMath::Max(0.f, MagicAttack * DeathPusDamageMultiplier);
        Pool->InitializeFrom(this, ScaledPus);
        UGameplayStatics::FinishSpawningActor(Pool, DeathPusAnchor);
    }
}

void AFatZombie::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(DeathRagdollTimer);
    Super::EndPlay(Reason);
}

void AFatZombie::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    if (auto* Animation = GetBlendedAnimation())
        Animation->BeginHitReaction(Clip, Combat->IsParryReaction()?Combat->GetParryDirection():IncomingHitDirection, Combat->IsParryReaction(), 0.08f);
}

void AFatZombie::SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining)
{
    // The shared parry presentation skips .1 s of hit lead-in. The rewind must
    // start at the exact interruption frame, using unshifted reaction time.
    const float ReactionElapsed = Combat->IsParryReaction() ? FMath::Max(0.f, Elapsed - .1f) : Elapsed;
    if (auto* Animation = GetBlendedAnimation()) Animation->SetHitReactionTime(ReactionElapsed, Remaining);
}

void AFatZombie::StartDeathPresentation()
{
    GetMesh()->SetSimulatePhysics(false);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (DeathClip)
        if (auto* Animation = GetBlendedAnimation())
            Animation->TransitionTo(DeathClip, false, false, AnimationBlendSeconds);
    if (!bDeathRagdoll) return;
    // Physics takes over mid-fall, at 60% of the authored death animation.
    const float Delay = DeathClip ? DeathClip->GetPlayLength() * MonsterCombatTuning::DeathAnimationFraction : FMath::Max(0.f, RagdollDelay);
    if (Delay > 0.f) GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::StartDeathRagdoll, Delay, false);
    else StartDeathRagdoll();
}

void AFatZombie::StartDeathRagdoll()
{
    if (State != ENurseState::Dead || bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    const auto* Physics = BodyMesh->GetPhysicsAsset();
    if (!Physics || Physics->FindBodyIndex(TEXT("FatZombieRoot")) == INDEX_NONE || Physics->ConstraintSetup.IsEmpty())
    {
        UE_LOG(LogTemp, Error, TEXT("FAT_RAGDOLL_ASSET_MISSING %s: install the prepared combat physics asset"), *GetName());
        return;
    }
    // Timers run independently of animation evaluation. Sample the handoff pose
    // before constructing physics bodies; never jump to the completed fall.
    MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
    if (DeathClip)
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->HoldClipAtTime(DeathClip->GetPlayLength() * MonsterCombatTuning::DeathAnimationFraction);
            MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
        }
    BodyMesh->RefreshBoneTransforms();
    if (Knockdown)
    {
        Knockdown->StartDeath(DeathClip,DeathClip?DeathClip->GetPlayLength()*MonsterCombatTuning::DeathAnimationFraction:0.f);
        bRagdollActive=BodyMesh->IsSimulatingPhysics();
        return;
    }
    BodyMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    BodyMesh->SetCollisionProfileName(TEXT("Ragdoll"));
    BodyMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    BodyMesh->bPauseAnims = true;
    BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    BodyMesh->SetAllBodiesSimulatePhysics(true);
    BodyMesh->SetSimulatePhysics(true);
    BodyMesh->SetAllPhysicsLinearVelocity(FVector::ZeroVector);
    BodyMesh->SetAllPhysicsAngularVelocityInRadians(FVector::ZeroVector);
    // A non-contact root follows the pelvis and keeps the imported scaled root
    // aligned with physical bones; it must never act as a sphere on the floor.
    if (auto* Root = BodyMesh->GetBodyInstance(TEXT("FatZombieRoot")))
        Root->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->WakeAllRigidBodies();
    // Gravity continues the authored fall. A directional kick remains only a
    // missing-clip fallback, so an animated handoff does not add a second hit.
    if (!DeathClip)
        BodyMesh->AddImpulse(IncomingHitDirection.GetSafeNormal2D() * FMath::Clamp(RagdollImpulseSpeed, 0.f, 300.f), TEXT("Hips"), true);
    bRagdollActive = true;
    GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::FreezeDeathRagdoll, 4.5f, false);
    UE_LOG(LogTemp, Display, TEXT("FAT_RAGDOLL_STARTED %s bodies=%d constraints=%d"), *GetName(), Physics->SkeletalBodySetups.Num(), Physics->ConstraintSetup.Num());
}

void AFatZombie::FreezeDeathRagdoll()
{
    if (State != ENurseState::Dead || !bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    if (!BodyMesh) return;
    FPoseSnapshot FrozenPose;
    MonsterRagdollPhysics::CapturePose(BodyMesh, FrozenPose);
    BodyMesh->PutAllRigidBodiesToSleep();
    BodyMesh->SetSimulatePhysics(false);
    BodyMesh->SetAllBodiesSimulatePhysics(false);
    BodyMesh->SetAllBodiesPhysicsBlendWeight(0.f);
    if (FrozenPose.bIsValid)
    {
        BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
        if (auto* Animation = GetBlendedAnimation())
            Animation->HoldSnapshot(FrozenPose);
        MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
    }
    GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
}
