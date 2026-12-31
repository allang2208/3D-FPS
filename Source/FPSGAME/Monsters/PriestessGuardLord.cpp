#include "PriestessGuardLord.h"
#include "MonsterMeleeFootwork.h"
#include "PriestessGuardTuning.h"
#include "PriestessGuardAnimInstance.h"
#include "PriestessGuardTracks.inl"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"

namespace PriestessTracks
{
    using M = EPriestessMotion;
    constexpr float Hz = 60.f;
    constexpr float FeetOffset = 94.2f;
    using PriestessGuardTuning::WalkSpeed;
    using PriestessGuardTuning::RunSpeed;
    constexpr float WalkAt = 300.f;
    constexpr float ResumeRunAt = 380.f;
    constexpr float FullRunAt = 440.f;
    using PriestessGuardTuning::MeleeReach;
    using PriestessGuardTuning::SweepReach;
    constexpr TCHAR Root[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/");
    constexpr TCHAR Mesh[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Mesh/SK_PG_Guard_Halberd.SK_PG_Guard_Halberd");
    constexpr TCHAR WakePath[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/FX/SM_PG_WhirlwindWake.SM_PG_WhirlwindWake");
    constexpr TCHAR WindPath[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/FX/M_PG_Whirlwind.M_PG_Whirlwind");
    constexpr const TCHAR* Names[] = {
        TEXT("Idle"), TEXT("Walk"), TEXT("Run"), TEXT("IdleToWalk"), TEXT("WalkToIdle"), TEXT("WalkToRun"), TEXT("RunToWalk"),
        TEXT("Thrust"), TEXT("Sweep"), TEXT("Chop"), TEXT("ChargeThrust"), TEXT("Whirlwind"),
        TEXT("Hit"), TEXT("HitToStun"), TEXT("StunIn"), TEXT("Stun"), TEXT("StunOut"), TEXT("StunToDown"), TEXT("Knockdown"), TEXT("GetUp"),
        TEXT("Death"), TEXT("DeathDown")
    };
    static_assert(UE_ARRAY_COUNT(Names) == int32(M::Dead)+2);
    constexpr TCHAR DropPath[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Weapon/SM_PG_Halberd.SM_PG_Halberd");

    FString ClipPath(const TCHAR* Suffix)
    {
        return FString::Printf(TEXT("%sAnimations/A_PG_%s.A_PG_%s"), Root, Suffix, Suffix);
    }

    const FTrack* Track(M Motion)
    {
        switch (Motion)
        {
            case M::Thrust: return &Thrust;
            case M::Sweep: return &Sweep;
            case M::Chop: return &Chop;
            case M::ChargeThrust: return &ChargeThrust;
            case M::Whirlwind: return &Whirlwind;
            default: return nullptr;
        }
    }
}

// A client that skipped the last attack must receive the new start time, serial and FX
// correction together, even when the same attack is repeated. No per-frame RPCs.
bool FPriestessAction::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& Success)
{
    static_assert(uint8(EPriestessMotion::StepBack) < 32);
    // Free movement uses the existing three locomotion codes in the same packet.
    // A proxy must not infer a sprint from the last velocity of a moving attack.
    uint8 Code = Ar.IsLoading() ? 0 : uint8(Motion == EPriestessMotion::Idle ? Gait : Motion);
    Ar.SerializeBits(&Code, 5);
    Ar << Serial << Started;
    if (Code > uint8(EPriestessMotion::StepBack) || !FMath::IsFinite(Started))
    {
        Success = false;
        return false;
    }
    if (Ar.IsLoading())
    {
        const bool Travel = Code <= uint8(EPriestessMotion::Run);
        Motion = Travel ? EPriestessMotion::Idle : EPriestessMotion(Code);
        Gait = Travel ? EPriestessMotion(Code) : EPriestessMotion::Idle;
    }
    Success = true;
    if (PriestessGuardTuning::IsRegular(Motion) || Motion==EPriestessMotion::Whirlwind) Ar << StepCm;
    else if (Ar.IsLoading()) StepCm = 0;
    // A late peer may not have seen the previous hit. Keep both peers on the same clip and phase.
    uint8 Bridge = bReactionBridge ? 1 : 0;
    if (Motion == EPriestessMotion::Stun || Motion == EPriestessMotion::Knockdown || Motion == EPriestessMotion::Dead)
        Ar.SerializeBits(&Bridge, 1);
    else Bridge = 0;
    bReactionBridge = Bridge != 0;
    if (Motion == EPriestessMotion::Whirlwind)
    {
        uint16 Angle = Ar.IsLoading() ? 0 : FRotator::CompressAxisToShort(Heading);
        Ar << Angle << BlockedFrame;
        if (Ar.IsLoading()) Heading = FRotator::DecompressAxisFromShort(Angle);
        WakeOrigin.NetSerialize(Ar, Map, Success);
    }
    else if (Ar.IsLoading())
    {
        WakeOrigin = FVector::ZeroVector;
        Heading = 0.f;
        BlockedFrame = -1.f;
    }
    Success = Success && !Ar.IsError() && FMath::IsFinite(BlockedFrame);
    return true;
}

const TCHAR* APriestessGuardLord::MeshPath() { return PriestessTracks::Mesh; }

void APriestessGuardLord::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    if (!bIncludeVisuals) return;
    Out.AddUnique(FSoftObjectPath(MeshPath()));
    Out.AddUnique(FSoftObjectPath(PriestessTracks::DropPath));
    for (const TCHAR* Suffix : PriestessTracks::Names)
        Out.AddUnique(FSoftObjectPath(PriestessTracks::ClipPath(Suffix)));
    Out.AddUnique(FSoftObjectPath(PriestessTracks::WakePath));
    Out.AddUnique(FSoftObjectPath(PriestessTracks::WindPath));
    GatherGuardSounds(Out);
}

APriestessGuardLord::APriestessGuardLord(const FObjectInitializer& Initializer)
    : Super(Initializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetCullDistanceSquared(FMath::Square(9500.f));
    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    AIControllerClass = AMonsterAIController::StaticClass();
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    Tags.AddUnique(TEXT("Enemy"));
    Tags.AddUnique(TEXT("Lord"));
    Tags.AddUnique(TEXT("PriestessGuard"));
    BaseEyeHeight = 68.f;
    GetCapsuleComponent()->InitCapsuleSize(34.f, 92.f);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    // The movement capsule must not intercept a shot before the animated armor does.
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
    GetMesh()->SetRelativeLocationAndRotation(FVector(0,0,-PriestessTracks::FeetOffset), FRotator(0,-90,0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetCanEverAffectNavigation(false);
    GetMesh()->SetVisibleInRayTracing(false);
    GetMesh()->bAffectDistanceFieldLighting=false;
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    GetMesh()->bEnableUpdateRateOptimizations = true;
    InitShotVolumes();
    bUseControllerRotationYaw = false;
    auto* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = true;
    Move->RotationRate = FRotator(0,450,0);
    Move->MaxWalkSpeed = PriestessTracks::WalkSpeed;
    Move->MaxAcceleration = 2000.f;
    Move->BrakingDecelerationWalking = 2300.f;
    Move->bCanWalkOffLedges = false;
    Move->MaxStepHeight = 40.f;
    Move->SetUpdateNavAgentWithOwnersCollisions(false);
    Move->NavAgentProps.AgentRadius = 34.f;
    Move->NavAgentProps.AgentHeight = 184.f;
    Move->NavAgentProps.AgentStepHeight = 40.f;

    Wake = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WhirlwindWake"));
    Wake->SetupAttachment(GetCapsuleComponent());
    Wake->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Wake->SetCanEverAffectNavigation(false);
    Wake->SetGenerateOverlapEvents(false);
    Wake->SetCastShadow(false);
    Wake->SetVisibleInRayTracing(false);
    Wake->bAffectDistanceFieldLighting = false;
    Wake->bReceivesDecals = false;
    Wake->SetCullDistance(5000.f);
    Wake->SetVisibility(false);
}

void APriestessGuardLord::BeginPlay()
{
    Home = GetActorLocation();
    Super::BeginPlay();
    if (HasAuthority())
    {
        MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
        Health = MaxHealth;
        MonsterToughnessProfiles::Apply(this, Rank);
    }
    UpdatePlayback(0.f);
    if (GetNetMode() != NM_DedicatedServer)
    {
        GetMesh()->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr, MeshPath()));
        DropMesh = LoadObject<UStaticMesh>(nullptr, PriestessTracks::DropPath);
        for (const TCHAR* Suffix : PriestessTracks::Names)
            Clips.Add(LoadObject<UAnimSequence>(nullptr, *PriestessTracks::ClipPath(Suffix)));
        GetMesh()->SetAnimInstanceClass(UPriestessGuardAnimInstance::StaticClass());
        GetMesh()->AddTickPrerequisiteActor(this);
        Wake->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, PriestessTracks::WakePath));
        Wind = Wake->CreateDynamicMaterialInstance(0, LoadObject<UMaterialInterface>(nullptr, PriestessTracks::WindPath));
        PrepareGuardAudio();
    }
    OnRep_Action();
    UpdateShotVolumes();
}

void APriestessGuardLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(APriestessGuardLord, Action);
    DOREPLIFETIME(APriestessGuardLord, Health);
    DOREPLIFETIME(APriestessGuardLord, MaxHealth);
}

double APriestessGuardLord::Clock() const
{
    const AGameStateBase* GS = GetWorld()->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

float APriestessGuardLord::ActionTime() const
{
    return FMath::Max(0.f, float(Clock() - Action.Started));
}

UAnimSequence* APriestessGuardLord::Clip(EPriestessMotion Motion) const
{
    using M = EPriestessMotion;
    if (Motion==M::Dead)
    {
        const int32 Death=int32(M::Dead)+(Action.bReactionBridge?1:0);
        if (Clips.IsValidIndex(Death) && Clips[Death] && DropMesh) return Clips[Death].Get();
        Motion=M::Knockdown; // Preserve a complete held-weapon fallback on an incomplete install.
    }
    const int32 Index=int32(Motion==M::StepBack?M::Walk:Motion);
    return Clips.IsValidIndex(Index) ? Clips[Index].Get() : nullptr;
}

void APriestessGuardLord::OnRep_Action()
{
    GetCharacterMovement()->bOrientRotationToMovement = Action.Motion == EPriestessMotion::Idle;
    UpdatePlayback(0.f);
    if (Action.Motion == EPriestessMotion::Dead)
    {
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        for (auto* Query : {HelmetQuery.Get(), CuirassQuery.Get(), LowerQuery.Get()})
            Query->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ShotHistory.Reset();
        if (auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            Contacts->UnregisterEntity(this);
    }
    UpdateWake();
}

void APriestessGuardLord::Enter(EPriestessMotion Motion, float OffsetSeconds)
{
    // Hold/attack BT nodes may skip SetLocomotion(false) while busy. A new
    // pursuit request must arrive before an old path can drive the next gait.
    bTravelRequested = bReturnTravel = false;
    ApproachTarget.Reset();
    MovingTime = StoppedTime = RunningTime = SlowingTime = 0.f;
    Action.Gait = EPriestessMotion::Idle;
    GetCharacterMovement()->MaxWalkSpeed = PriestessTracks::WalkSpeed;
    Action.bReactionBridge = (Action.Motion == EPriestessMotion::Hit && Motion == EPriestessMotion::Stun)
        || (Action.Motion == EPriestessMotion::Stun && Motion == EPriestessMotion::Knockdown);
    if (Motion==EPriestessMotion::Dead && IsMonsterKnockedDown())
    {
        // A kill on the ground must neither pop upright nor skip the release.
        // Mirror the incoming get-up phase into the matching fall posture.
        const float Frame=ActionTime()*PriestessTracks::Hz;
        // Source frame -> death frame, fitted to the pelvis, head, hands
        // and feet. Preserve the planted heels during the early get-up.
        struct FPhase { float Source, Entry; };
        constexpr FPhase Down[]={{0,0},{55,55},{64,61},{82,67},{102,72}};
        constexpr FPhase Rise[]={{0,72},{20,67},{40,65},{46,64},{52,44},
            {64,39},{83,31},{105,26},{130,21},{142,1},{158,0}};
        const auto EntryAt=[Frame](const auto& Keys)
        {
            for (int32 I=1; I<int32(UE_ARRAY_COUNT(Keys)); ++I)
            {
                if (Frame>Keys[I].Source) continue;
                return FMath::Lerp(Keys[I-1].Entry,Keys[I].Entry,
                    (Frame-Keys[I-1].Source)/(Keys[I].Source-Keys[I-1].Source));
            }
            return Keys[UE_ARRAY_COUNT(Keys)-1].Entry;
        };
        const float Entry=Action.Motion==EPriestessMotion::Knockdown?EntryAt(Down):EntryAt(Rise);
        Action.bReactionBridge=Entry>10.f;
        OffsetSeconds=Entry/PriestessTracks::Hz;
    }
    Action.Motion = Motion;
    StrikeOrigin = GetActorLocation();
    PursuitAllowance = 0.f;
    if (PriestessGuardTuning::IsRegular(Motion))
    {
        const float Outward=PriestessGuardTuning::RecedingSpeed(StrikeTarget.Get(),StrikeOrigin);
        PursuitAllowance=FMath::Min(90.f,Outward*PriestessTracks::Track(Motion)->Peak/PriestessTracks::Hz);
    }
    Action.StepCm = PlanAttackStep(Motion);
    Action.Started = Clock() - OffsetSeconds;
    Action.Heading = Motion == EPriestessMotion::Whirlwind ? GetActorRotation().Yaw : 0.f;
    Action.WakeOrigin = Motion == EPriestessMotion::Whirlwind ? GetActorLocation() : FVector::ZeroVector;
    Action.BlockedFrame = -1.f;
    ++Action.Serial;
    SoundedPasses = 0;
    LastFrame = 0.f;
    bStopped = false;
    HitVictims.Reset();
    WhirlwindDownVictims.Reset();
    if (!PriestessTracks::Track(Motion) && Motion != EPriestessMotion::StepBack) StrikeTarget.Reset();
    if (Motion != EPriestessMotion::Idle)
    {
        GetCharacterMovement()->StopMovementImmediately();
        ConsumeMovementInputVector();
    }
    OnRep_Action();
    ForceNetUpdate();
}

void APriestessGuardLord::UpdateWake()
{
    if (!Wind) return;
    const float Frame = ActionTime() * PriestessTracks::Hz;
    const bool Active = !IsMonsterDead() && Action.Motion == EPriestessMotion::Whirlwind && Frame >= 24.f && Frame < 126.f;
    if (Wake->IsVisible() != Active)
    {
        Wake->SetAbsolute(Active, Active, false);
        if (!Active) Wake->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
        Wake->SetVisibility(Active);
    }
    if (!Active) return;
    // The strip contains the original forward curve. Offset it only by the
    // difference from actual travel, starting at the replicated launch pivot.
    const float MovingFrame = Action.BlockedFrame >= 0.f ? FMath::Min(Frame,Action.BlockedFrame) : Frame;
    const float Correction = PriestessGuardTuning::SpinTravelScale * PriestessTracks::Whirlwind.Distance(MovingFrame)
        - PriestessTracks::Whirlwind.Distance(Frame);
    FVector Origin = Action.WakeOrigin + FRotator(0,Action.Heading,0).Vector() * Correction;
    Origin.Z = GetActorLocation().Z;
    Wake->SetWorldLocationAndRotation(Origin - FVector(0,0,PriestessTracks::FeetOffset), FRotator(0,Action.Heading-90.f,0));
    Wind->SetScalarParameterValue(TEXT("PG_WindFrame"), Frame);
}

bool APriestessGuardLord::HasHardControl() const
{
    const UCombatStatusFormula* Status = Combat->ResolveStatusComponent();
    return (Status && (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()))
        || Combat->IsImmobileReaction() || Combat->bStunned || Combat->StunSecondsRemaining() > 0.f;
}

bool APriestessGuardLord::IsMonsterKnockedDown() const
{
    return Action.Motion == EPriestessMotion::Knockdown || Action.Motion == EPriestessMotion::GetUp;
}

bool APriestessGuardLord::IsMonsterControlled() const
{
    return IsMonsterKnockedDown() || Action.Motion == EPriestessMotion::Hit || Action.Motion == EPriestessMotion::Stun || HasHardControl();
}

bool APriestessGuardLord::IsMonsterBusy() const
{
    return IsMonsterDead() || Action.Motion != EPriestessMotion::Idle || HasHardControl();
}

bool APriestessGuardLord::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
    OutHealth = Health;
    OutMaxHealth = MaxHealth;
    OutName = DisplayName;
    return true;
}

void APriestessGuardLord::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
    if (!HasAuthority() || IsMonsterBusy()) return;
    bTravelRequested = bMoving;
    bReturnTravel = bMoving && bReturning;
    UpdateApproachSpeed();
}

float APriestessGuardLord::GetMonsterStopRange() const
{
    // A moving opponent will have vacated the normal stop point by contact.
    const float Outward=PriestessGuardTuning::RecedingSpeed(PursuitTarget.Get(),GetActorLocation());
    return PriestessGuardTuning::Stop - FMath::Clamp((Outward-50.f)*.34f,0.f,105.f);
}

float APriestessGuardLord::GetMonsterStopHoldGrace() const
{
    // A thrust can already reach a stationary target at this distance. Do not
    // request a short pursuit between the end of recovery and the next strike.
    return AttackReady > 0. && Clock() < AttackReady &&
        PriestessGuardTuning::RecedingSpeed(PursuitTarget.Get(),GetActorLocation()) < PriestessGuardTuning::PressThreshold
        ? PriestessTracks::MeleeReach - GetMonsterStopRange() : 0.f;
}

void APriestessGuardLord::UpdateApproachSpeed()
{
    using namespace PriestessTracks;
    auto* Move = GetCharacterMovement();
    const APawn* Target = PursuitTarget.Get();
    if (bReturnTravel || !Target)
    {
        bWalkingIn = false;
        Move->MaxWalkSpeed = bReturnTravel ? RunSpeed : WalkSpeed;
        return;
    }
    const float Range = FVector::Dist2D(GetActorLocation(), Target->GetActorLocation());
    const float Outward = PriestessGuardTuning::RecedingSpeed(Target,GetActorLocation());
    // Keep pursuit brisk until the last few steps. A retreating opponent must
    // open a real gap before we switch out of the approach walk.
    if (Outward >= PriestessGuardTuning::PressThreshold) bWalkingIn = false;
    else if (Range <= WalkAt) bWalkingIn = true;
    else if (Range >= ResumeRunAt) bWalkingIn = false;
    const float Weight = bWalkingIn || !bTravelRequested ? 0.f : FMath::SmoothStep(WalkAt, FullRunAt, Range);
    // Distance-only braking used to converge to the player's backpedal speed
    // outside melee range. Preserve positive closing speed until the BT commits.
    const float Closing = FMath::Lerp(WalkSpeed,Outward+270.f,FMath::SmoothStep(35.f,130.f,Outward));
    Move->MaxWalkSpeed = bTravelRequested
        ? FMath::Min(RunSpeed,FMath::Max(Closing,FMath::Lerp(WalkSpeed,RunSpeed,Weight))) : WalkSpeed;
}

void APriestessGuardLord::UpdateTravelGait(float Dt)
{
    using M = EPriestessMotion;
    if (!HasAuthority() || Action.Motion != M::Idle || Dt <= 0.f) return;
    UpdateApproachSpeed();
    const float Speed = GetVelocity().Size2D();
    const bool Moving = bTravelRequested && GetCharacterMovement()->IsMovingOnGround()
        && Speed > (Action.Gait == M::Idle ? 18.f : 8.f);
    const bool Sprint = Moving && !bWalkingIn && (bReturnTravel || PursuitTarget.IsValid())
        && Speed > (Action.Gait == M::Run ? 205.f : 265.f);
    MovingTime = Moving ? FMath::Min(.2f, MovingTime + Dt) : 0.f;
    StoppedTime = Moving ? 0.f : FMath::Min(.2f, StoppedTime + Dt);
    RunningTime = Sprint ? FMath::Min(.2f, RunningTime + Dt) : 0.f;
    SlowingTime = Moving && !Sprint ? FMath::Min(.2f, SlowingTime + Dt) : 0.f;

    M Desired = Action.Gait;
    if (StoppedTime >= .10f) Desired = M::Idle;
    else if (Moving)
    {
        if (Sprint && (Action.Gait == M::Run || RunningTime >= .12f)) Desired = M::Run;
        else if (Action.Gait == M::Run)
        {
            if (bWalkingIn || SlowingTime >= .10f) Desired = M::Walk;
        }
        else if (MovingTime >= .055f && !Sprint) Desired = M::Walk;
    }
    if (Desired == Action.Gait) return;
    Action.Gait = Desired;
    ForceNetUpdate();
}

void APriestessGuardLord::OnMonsterReachedHome()
{
    if (!HasAuthority() || IsMonsterDead()) return;
    PursuitTarget.Reset();
    Health = MaxHealth;
    CancelMonsterAttack();
}

void APriestessGuardLord::AimAt(const FVector& Location, float Degrees)
{
    const FVector Delta = Location - GetActorLocation();
    if (Delta.SizeSquared2D() > 1.)
        SetActorRotation(FRotator(0, FMath::FixedTurn(float(GetActorRotation().Yaw), float(Delta.Rotation().Yaw), Degrees), 0));
}

void APriestessGuardLord::FaceMonsterCombatTarget(APawn* Target, float DeltaSeconds)
{
    if (!IsMonsterBusy() && IsValid(Target)) AimAt(Target->GetActorLocation(), 460.f * DeltaSeconds);
}

bool APriestessGuardLord::HasMonsterCloseSight(APawn* Target) const
{
    if (!IsValid(Target)) return false;
    const FVector Origin = GetActorLocation() + FVector(0,0,22);
    return MonsterSpellAim::ClearSegment(this, Target, Origin, VillageDefenseCombat::Aim(Target, Origin));
}

FVector APriestessGuardLord::Lead(APawn* Target, EPriestessMotion Motion, float Frame) const
{
    using namespace PriestessTracks;
    const FTrack& Info = *Track(Motion);
    const FVector Origin = GetActorLocation();
    const float Remaining = FMath::Max(0.f, (Info.Peak - Frame) / Hz);
    const FVector Direct = Target->GetActorLocation();
    FVector Point;
    if (Motion == M::ChargeThrust)
    {
        // Intercept the shaft tip, not the capsule. Use effective speed including the final extension.
        const float TipSpeed = (Info.Distance(Info.Peak) + Info.Samples[Info.Peak - Info.Start].Tip.Y) / (Info.Peak / Hz);
        Point = MonsterSpellAim::InterceptPoint2D(this, Target, Origin, TipSpeed, 0.f, TipSpeed * Remaining, 360.f, .88f);
    }
    else
    {
        const bool Pursuing=PriestessGuardTuning::RecedingSpeed(Target,Origin)>=PriestessGuardTuning::PressThreshold;
        const float MaxLead = Pursuing ? 260.f : Motion == M::Whirlwind ? 220.f : Motion == M::Sweep ? 65.f : 115.f;
        Point = MonsterSpellAim::PredictTargetPosition(this, Target, Remaining, MaxLead, Pursuing ? 1.f : .88f);
    }
    if (!Point.Equals(Direct, 1.) && !MonsterSpellAim::ClearSegment(this, Target, Origin, Point)) return Direct;
    return Point;
}

EPriestessMotion APriestessGuardLord::SelectStrike(APawn* Target, bool bCommit) const
{
    using M = EPriestessMotion;
    const double Now = Clock();
    if (!HasAuthority() || IsMonsterBusy() || Now < AttackReady || !GetCharacterMovement()->IsMovingOnGround()
        || !IsValid(Target) || !MonsterTargeting::IsLivingOpponent(Target)) return M::Idle;
    const FVector From = GetActorLocation();
    const FVector Delta = Target->GetActorLocation() - From;
    const float Range = Delta.Size2D();
    if (Range > 850.f || FMath::Abs(Delta.Z) > GetMonsterVerticalTolerance()) return M::Idle;
    const FVector Dir = Delta.GetSafeNormal2D();
    const float Facing = GetActorForwardVector() | Dir;
    const float Outward=PriestessGuardTuning::RecedingSpeed(Target,From);
    const bool Pursuing=Outward>=PriestessGuardTuning::PressThreshold;
    if (Range >= (Pursuing ? 435.f : 690.f) && Now >= ChargeReady && Facing > .985f && FMath::Abs(Delta.Z) < 80.f && HasMonsterCloseSight(Target))
    {
        // Judge a retreating target at the fixed R9 thrust beat, not at the
        // shorter flight time of an imaginary projectile fired from the feet.
        const float Seconds=PriestessTracks::ChargeThrust.Peak/PriestessTracks::Hz;
        const FVector Intercept = (Pursuing
            ? MonsterSpellAim::PredictTargetPosition(this,Target,Seconds,430.f,1.f)
            : Lead(Target,M::ChargeThrust,0.f)) - From;
        if (Intercept.Size2D() >= 650.f && Intercept.Size2D() <= (Pursuing?850.f:870.f) &&
            (GetActorForwardVector() | Intercept.GetSafeNormal2D()) > .88f)
            return M::ChargeThrust;
    }
    if (Range > 435.f || !HasMonsterCloseSight(Target)) return M::Idle;
    const float SideSpeed = FMath::Abs(Target->GetVelocity() | FVector(-Dir.Y,Dir.X,0));
    if (Now >= SpinReady)
    {
        const float Entry=PriestessGuardTuning::SpinEntry(Range,Outward);
        const auto CanSweepPast=[&](float Frame,float ForwardReach)
        {
            const float Travel=PriestessTracks::Whirlwind.Distance(Frame)*PriestessGuardTuning::SpinTravelScale;
            // A server tick can include multiple blade samples, all tested
            // against the latest pawn position. Budget that drift before release.
            const float Slack=Pursuing?FMath::Min(GetWorld()->GetDeltaSeconds(),.067f):0.f;
            return Range+Outward*(Frame/PriestessTracks::Hz+Slack)<=Entry+Travel+ForwardReach;
        };
        // The two front passes occur at R9 frames 34 and 74. Do not spend
        // the cooldown spinning behind a lone opponent who is walking away.
        if ((Range > PriestessTracks::MeleeReach || (Pursuing && Range>=160.f)) && Facing>.65f &&
            (CanSweepPast(34.f,206.f) || (!Pursuing && CanSweepPast(74.f,196.f)))) return M::Whirlwind;
        if (Range <= PriestessTracks::MeleeReach)
        {
            TArray<APawn*> Nearby;
            MonsterTargeting::GatherAreaOpponents(GetWorld(), From, PriestessTracks::SweepReach, Nearby);
            for (APawn* Other : Nearby)
                if (Other != Target && IsValid(Other) && MonsterTargeting::IsLivingOpponent(Other) && HasMonsterCloseSight(Other))
                    return M::Whirlwind;
        }
    }
    if (Range > PriestessTracks::MeleeReach || Facing < .38f) return M::Idle;
    if (!Pursuing && Range < 145.f && Facing > .75f && Now >= StepReady) return M::StepBack;

    // Trigger distances use the project standard. The armed step closes only the
    // gap to the physical R9 contact, and ApplyBlade still requires a real crossing.
    const float Near = 1.f - FMath::SmoothStep(190.f, PriestessTracks::MeleeReach, Range);
    const float Lateral = FMath::SmoothStep(45.f, 190.f, SideSpeed);
    float Thrust = Now >= ThrustReady && Facing >= .85f ? 1.f + 2.f * (1.f - Near) : 0.f;
    float Chop = Now >= ChopReady && Facing >= .76f ? 1.5f + 1.5f * (1.f - Lateral) : 0.f;
    float Sweep = Now >= SweepReady && Range <= PriestessTracks::SweepReach ? 2.f + 2.f * Near + 3.f * Lateral : 0.f;
    if (Outward>0.f)
    {
        const APawn* Body=MonsterTargeting::ContactBody(Target);
        float Radius=0.f,HalfHeight=0.f;
        Body->GetSimpleCollisionCylinder(Radius,HalfHeight);
        const auto LaunchLimit=[&](M Strike)
        {
            const float Drift=Outward*PriestessTracks::Track(Strike)->Peak/PriestessTracks::Hz;
            const float MaxStepReach=PriestessGuardTuning::BladeGap(Strike,Radius)+PriestessGuardTuning::MaxStep-5.f;
            return FMath::Min(MaxStepReach,PriestessGuardTuning::ContactLimit(Strike)+FMath::Min(90.f,Drift))-Drift;
        };
        if (Range>LaunchLimit(M::Thrust)) Thrust=0.f;
        const float SweepLimit=LaunchLimit(M::Sweep);
        float ChopLimit=LaunchLimit(M::Chop);
        // At walking speed chop used to win the race by only four centimetres,
        // starving the weighted sweep choice. Wait for the shared window only
        // when the two windows are adjacent and both moves are ready.
        if (Pursuing && Sweep>0.f && ChopLimit>SweepLimit && ChopLimit-SweepLimit<=8.f &&
            SweepLimit>GetMonsterStopRange()) ChopLimit=SweepLimit;
        if (Range>ChopLimit) Chop=0.f;
        if (Range>SweepLimit) Sweep=0.f;
    }

    // Blackboard refresh, the pursuit task and TryAttack can all ask in one frame.
    // Only the actual authority-side start consumes a random draw or a cooldown.
    if (Thrust + Chop + Sweep <= 0.f) return M::Idle;
    if (!bCommit) return Thrust > 0.f ? M::Thrust : Chop > 0.f ? M::Chop : M::Sweep;
    if (LastRegular == M::Thrust && Chop + Sweep > 0.f) Thrust = 0.f;
    if (LastRegular == M::Chop && Thrust + Sweep > 0.f) Chop = 0.f;
    if (LastRegular == M::Sweep && Thrust + Chop > 0.f) Sweep = 0.f;
    const float Draw = FMath::FRand() * (Thrust + Chop + Sweep);
    if (Draw < Thrust) return M::Thrust;
    if (Draw < Thrust + Chop) return M::Chop;
    return Sweep > 0.f ? M::Sweep : Chop > 0.f ? M::Chop : M::Thrust;
}

bool APriestessGuardLord::CanMonsterAttack(APawn* Target) const
{
    return SelectStrike(Target, false) != EPriestessMotion::Idle;
}

bool APriestessGuardLord::TryStartMonsterAttack(APawn* Target)
{
    using M = EPriestessMotion;
    const M Choice = SelectStrike(Target, true);
    if (Choice == M::Idle) return false;
    const double Now = Clock();
    StrikeTarget = Target;
    if (Choice == M::StepBack)
    {
        StepReady = Now + 2.5;
        Enter(Choice);
        return true;
    }
    if (Choice == M::Whirlwind) SpinReady = Now + WhirlwindCooldown;
    else if (Choice == M::ChargeThrust) ChargeReady = Now + ChargeCooldown;
    else
    {
        LastRegular = Choice;
        if (Choice == M::Thrust) ThrustReady = Now + ThrustCooldown;
        else if (Choice == M::Sweep) SweepReady = Now + SweepCooldown;
        else if (Choice == M::Chop) ChopReady = Now + ChopCooldown;
    }
    // Wind-up steering in AdvanceStrike owns the turn, without a one-frame yaw snap.
    Enter(Choice);
    return true;
}

void APriestessGuardLord::StepAway(float Dt)
{
    APawn* Target = StrikeTarget.Get();
    auto* Move = GetCharacterMovement();
    if (!IsValid(Target) || !MonsterTargeting::IsLivingOpponent(Target) || !Move->IsMovingOnGround()
        || ActionTime() >= .74f || !HasMonsterCloseSight(Target)
        || PriestessGuardTuning::RecedingSpeed(Target,GetActorLocation()) >= PriestessGuardTuning::PressThreshold)
    {
        Enter(EPriestessMotion::Idle);
        return;
    }
    const FVector TargetLoc = MonsterTargeting::ContactBody(Target)->GetActorLocation();
    const FVector Away = GetActorLocation() - TargetLoc;
    AimAt(TargetLoc, 380.f * Dt);
    const float Remaining = GetMonsterStopRange() - Away.Size2D();
    if (Remaining <= 1.f) { Enter(EPriestessMotion::Idle); return; }
    const FVector Delta = Away.GetSafeNormal2D() * FMath::Min(Remaining, PriestessGuardTuning::BackSpeed * FMath::Min(Dt,.1f));
    FHitResult Floor, Obstacle;
    const FVector Start = GetActorLocation() + Delta;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(PriestessBackstep), false, this);
    Q.AddIgnoredActor(Target);
    if (!GetWorld()->LineTraceSingleByChannel(Floor, Start, Start-FVector(0,0,134), ECC_WorldStatic, Q) ||
        !Move->IsWalkable(Floor))
    {
        Enter(EPriestessMotion::Idle);
        return;
    }
    Move->SafeMoveUpdatedComponent(Delta, GetActorQuat(), true, Obstacle);
    Move->bForceNextFloorCheck = true;
    if (Obstacle.bBlockingHit && Action.Motion == EPriestessMotion::StepBack) Enter(EPriestessMotion::Idle);
}

void APriestessGuardLord::MoveStrike(float Distance, const TArray<APawn*>& Close)
{
    if (Distance < .001f || bStopped) return;
    auto* Move = CastChecked<UMonsterCharacterMovementComponent>(GetCharacterMovement());
    if (!Move->IsMovingOnGround()) { bStopped = true; return; }
    const FVector Dir = GetActorForwardVector().GetSafeNormal2D();
    const FVector Before = GetActorLocation();
    const auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    // Clamp against the actual body of the rider and any intervening player. Never acquire a pass-through lease.
    if (Contacts)
    {
        for (const APawn* P : Close)
        {
            if (!IsValid(P) || !MonsterTargeting::IsLivingOpponent(P)) continue;
            const APawn* Body = MonsterTargeting::ContactBody(P);
            if (!IsValid(Body)) continue;
            const FVector Rel = Body->GetActorLocation() - Before;
            if (FMath::Abs(Rel.Z) > 160. || FMath::Abs(Rel | GetActorRightVector()) > 84.) continue;
            // Keep the pole between the combatants. The contact subsystem adds the two hull radii.
            const float Clearance = Action.Motion == EPriestessMotion::ChargeThrust ? 122.f :
                Action.Motion == EPriestessMotion::Thrust ? 120.f : Action.Motion == EPriestessMotion::Chop ? 114.f : 80.f;
            // A receding target opens space before the forward plant. Reduce only
            // the extra pole clearance, never either physical contact hull.
            const float Yield = Action.Motion == EPriestessMotion::ChargeThrust ? 0.f :
                FMath::Clamp((PriestessGuardTuning::RecedingSpeed(Body,Before)-80.f)*.16f,0.f,42.f);
            Distance = Contacts->ClampMeleeLungeDelta(this, Body, Dir, Distance, Clearance-Yield);
        }
        Distance = Contacts->ClampMonsterStepToPlayers(this, Dir, Distance, 14.f);
    }
    if (Distance <= .001f) { bStopped = true; return; }
    // Advance in at most one R9 sample per step, including when a server frame spans several samples.
    FCollisionQueryParams Query(SCENE_QUERY_STAT(PriestessStep), false, this);
    FHitResult Floor;
    const FVector Probe = Before + Dir * Distance;
    if (!GetWorld()->LineTraceSingleByChannel(Floor, Probe, Probe - FVector(0,0,142), ECC_WorldStatic, Query)
        || !Move->IsWalkable(Floor))
    {
        bStopped = true;
        return;
    }
    Move->MoveAlongFloor(Dir * (Distance * PriestessTracks::Hz), 1.f / PriestessTracks::Hz);
    if (((GetActorLocation() - Before) | Dir) < Distance * .5f) bStopped = true;
}

void APriestessGuardLord::ApplyBlade(int32 Frame, const FVector& Feet, const TArray<APawn*>& Victims)
{
    using namespace PriestessTracks;
    const M Motion = Action.Motion;
    const FTrack& Info = *Track(Motion);
    if (Frame == Info.Split) HitVictims.Reset();
    const FBlade& Sample = Info.Samples[Frame - Info.Start];
    const FRotator Facing(0, GetActorRotation().Yaw - 90., 0);
    const auto At = [&](const FVector& Pt) { return Feet + Facing.RotateVector(Pt); };
    const FVector Tip = At(Sample.Tip), Heel = At(Sample.Heel), Edge = At(Sample.Edge), Toe = At(Sample.Toe);
    // Include the striking portion of the pole for close blocks, never the butt behind the guard.
    const FVector Shaft = FMath::Lerp(Tip, At(Sample.Butt), .64);
    const bool Pierce = Motion == M::Thrust || Motion == M::ChargeThrust;
    const float Margin = Pierce ? 10.f : 15.f;
    const float Factor = Motion == M::Whirlwind ? WhirlwindHitDamageMultiplier : Motion == M::ChargeThrust ? ChargeThrustDamageMultiplier :
        Motion == M::Chop ? ChopDamageMultiplier : Motion == M::Thrust ? ThrustDamageMultiplier : SweepDamageMultiplier;
    const float Damage = FMath::Max(0.f, PhysicalAttack * Factor);
    const uint16 Serial = Action.Serial;
    for (APawn* Victim : Victims)
    {
        if (!IsValid(Victim) || HitVictims.Contains(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
        const APawn* Body = MonsterTargeting::ContactBody(Victim);
        if (!IsValid(Body)) continue;
        float Radius = 0, Half = 0;
        Body->GetSimpleCollisionCylinder(Radius, Half);
        const FVector Center = Body->GetActorLocation();
        if (PriestessGuardTuning::IsRegular(Motion))
        {
            // Only actual, unobstructed advance can extend the outer distance gate.
            // The blade test below still uses the original mesh and collision radii.
            const float Credit=FMath::Min(PursuitAllowance,float(FVector::Dist2D(StrikeOrigin,Feet)));
            if (FVector::DistSquared2D(StrikeOrigin,Center) >
                FMath::Square(PriestessGuardTuning::ContactLimit(Motion)+Credit)) continue;
        }
        const FVector Height(0, 0, FMath::Max(0.f, Half - Radius));
        FVector Contact;
        const auto Touches = [&](const FVector& A, const FVector& B)
        {
            FVector Closest;
            FMath::SegmentDistToSegmentSafe(A, B, Center - Height, Center + Height, Contact, Closest);
            return FVector::DistSquared(Contact, Closest) <= FMath::Square(FMath::Max(18.f, Radius) + Margin);
        };
        if (!Touches(Tip, Shaft) && (Pierce || (!Touches(Heel, Edge) && !Touches(Edge, Toe) && !Touches(Toe, Tip)))) continue;
        if (!HasMonsterCloseSight(Victim) || !MonsterSpellAim::ClearSegment(this, Victim, GetActorLocation(), Contact)) continue;
        HitVictims.Add(Victim);
        const FVector Direction = (Center - GetActorLocation()).GetSafeNormal2D();
        FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), Contact, -Direction);
        Hit.TraceStart = GetActorLocation();
        Hit.TraceEnd = Contact;
        LandBlade(Victim, Damage, Direction, Hit, Frame >= Info.Split, Action.Started + Frame / double(Hz));
        if (Action.Serial != Serial || IsMonsterDead()) return; // synchronous parry
    }
}

void APriestessGuardLord::AdvanceStrike(float Frame)
{
    using namespace PriestessTracks;
    const FTrack& Info = *Track(Action.Motion);
    const uint16 Serial = Action.Serial;
    const float End = FMath::Min(Frame, float(Info.End));
    APawn* Target = StrikeTarget.Get();
    // Lock the travelling whirlwind before the first planted pivot. Never swivel during damage.
    const bool Spin=Action.Motion==M::Whirlwind;
    const float Lock = Spin ? PriestessGuardTuning::SpinPlant : float(Info.Release);
    const float To = FMath::Min(Lock, End);
    if (LastFrame < To && IsValid(Target) && MonsterTargeting::IsLivingOpponent(Target) && HasMonsterCloseSight(Target))
    {
        const float TurnRate = Action.Motion == M::ChargeThrust ? 75.f : 310.f;
        AimAt(Lead(Target, Action.Motion, To), TurnRate * (To - LastFrame) / Hz);
    }
    // Share one bounded broadphase query across both collision and damage substeps.
    TArray<APawn*> Nearby;
    const auto TravelAt = [&](float T)
    {
        const float Curve=Info.Distance(T)*(Spin?PriestessGuardTuning::SpinTravelScale:1.f);
        if (!Action.StepCm) return Curve;
        const float Phase=PriestessGuardTuning::StepPhase(Action.Motion,T,Action.StepCm);
        return Curve+Action.StepCm*PriestessGuardTuning::StepFraction(Phase);
    };
    if (!Spin && Action.Motion!=M::ChargeThrust && !bStopped && !Action.StepCm && !Info.Travel)
        MonsterMeleeSpacing::Beat(this, Target, LastFrame/Hz, End/Hz, float(Info.Release)/Hz, MonsterMeleeSpacing::EStep::Assist);
    const float Travel = TravelAt(End) - TravelAt(LastFrame);
    if ((!bStopped && Travel > 0.f) || (End >= Info.Start && LastFrame < Info.EndHit))
        MonsterTargeting::GatherAreaOpponents(GetWorld(), GetActorLocation(), 390.f + Travel, Nearby);
    float Prev = LastFrame;
    for (int32 I = FMath::FloorToInt(Prev) + 1; I <= FMath::CeilToInt(End); ++I)
    {
        const float T = FMath::Min(float(I), End);
        if ((Info.Travel || Action.StepCm) && !bStopped)
        {
            MoveStrike(TravelAt(T) - TravelAt(Prev), Nearby);
            if (Action.Serial != Serial) return;
            if (bStopped && Action.Motion == M::Whirlwind)
            {
                Action.BlockedFrame = T;
                ForceNetUpdate();
            }
        }
        if (Spin && Prev < Lock && T >= Lock)
        {
            // Anchor the visual strip after the measured entry step, including
            // an entry shortened by terrain or another character.
            Action.WakeOrigin=GetActorLocation();
            Action.Heading=GetActorRotation().Yaw;
            ForceNetUpdate();
        }
        if (I <= End && I >= Info.Start && I <= Info.EndHit)
            ApplyBlade(I, GetActorLocation() - FVector(0,0,FeetOffset), Nearby);
        if (Action.Serial != Serial) return;
        Prev = T;
    }
    LastFrame = End;
    // Use the authored recovery gate only if pursuit needs to resume. Preserve the full idle finish in range.
    const bool Resume = End >= Info.Recoverable && IsValid(Target) &&
        FVector::Dist2D(Target->GetActorLocation(),GetActorLocation()) > PriestessGuardTuning::ExtendedBase;
    if (End >= Info.End || Resume)
    {
        AttackReady = Clock() + (Info.End - End) / Hz + .18;
        Enter(M::Idle);
    }
}

void APriestessGuardLord::CancelMonsterAttack()
{
    if (HasAuthority() && (PriestessTracks::Track(Action.Motion) || Action.Motion == EPriestessMotion::StepBack))
        Enter(EPriestessMotion::Idle);
}

void APriestessGuardLord::InterruptMonsterAttack(float Seconds)
{
    using M = EPriestessMotion;
    if (!HasAuthority() || IsMonsterDead()) return;
    ControlUntil = FMath::Max(ControlUntil, Clock() + FMath::Max(.12f, Seconds));
    if (IsMonsterKnockedDown()) return;
    const bool Stun = Combat->bStunned || Combat->StunSecondsRemaining() > 0.f || Combat->IsToughnessBroken() || Seconds >= .9f;
    if (Action.Motion != M::Stun) Enter(Stun ? M::Stun : M::Hit);
}

void APriestessGuardLord::FinishMonsterHitReaction()
{
    using M = EPriestessMotion;
    if (!HasAuthority() || IsMonsterDead() || HasHardControl() || Clock() < ControlUntil) return;
    if (Action.Motion == M::Stun) Enter(M::StunOut);
    else if (Action.Motion == M::Hit) Enter(M::Idle);
}

bool APriestessGuardLord::TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds)
{
    if (!HasAuthority() || IsMonsterDead()) return false;
    if (auto* AI = Cast<AMonsterAIController>(GetController()))
    {
        AI->StopMovement();
        if (IsValid(Attacker)) AI->RememberDamage(Attacker);
    }
    const bool Down = Action.Motion == EPriestessMotion::Knockdown;
    ControlUntil = FMath::Max(ControlUntil, Clock() + FMath::Max(Down ? 0.f : 2.4f, DownSeconds));
    if (!Down) Enter(EPriestessMotion::Knockdown);
    if (!LaunchVelocity.IsNearlyZero()) LaunchCharacter(LaunchVelocity, true, true);
    return true;
}

void APriestessGuardLord::ExtendMonsterKnockdownControl(float Seconds)
{
    if (HasAuthority() && IsMonsterKnockedDown()) ControlUntil = FMath::Max(ControlUntil, Clock() + Seconds);
}

void APriestessGuardLord::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    using M = EPriestessMotion;
    if (IsMonsterDead())
    {
        if (Action.Motion == M::Dead && (MotionClock.Time < 144.f / PriestessTracks::Hz || MotionClock.Alpha<1.f))
            UpdatePlayback(DeltaSeconds);
        if (Wake->IsVisible()) UpdateWake();
        if (Action.Motion==M::Dead && (GetNetMode()==NM_DedicatedServer ||
            (MotionClock.Time>=144.f/PriestessTracks::Hz && MotionClock.Alpha>=1.f)))
        {
            // Age the weapon before freezing the last pose, including late
            // relevance. The lifespan timer and network actor stay alive.
            auto* Body=GetMesh();
            if (GetNetMode()!=NM_DedicatedServer && Body->GetSkeletalMeshAsset() && Body->GetAnimInstance())
            {
                Body->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
                Body->bEnableUpdateRateOptimizations=false;
                Body->TickAnimation(0.f,false);
                Body->RefreshBoneTransforms();
                Body->bPauseAnims=true;
            }
            Body->SetComponentTickEnabled(false);
            SetActorTickEnabled(false);
        }
        return;
    }
    if (HasAuthority())
    {
        const float Frame = ActionTime() * PriestessTracks::Hz;
        if (Action.Motion == M::StepBack)
        {
            if (HasHardControl()) InterruptMonsterAttack(.18f);
            else StepAway(DeltaSeconds);
        }
        else if (PriestessTracks::Track(Action.Motion))
        {
            if (HasHardControl()) InterruptMonsterAttack(.18f);
            else AdvanceStrike(Frame);
        }
        else if (Action.Motion == M::Hit || Action.Motion == M::Stun)
            FinishMonsterHitReaction();
        else if (Action.Motion == M::StunOut && Frame >= 22.f)
            Enter(M::Idle);
        else if (Action.Motion == M::Knockdown && Frame >= 144.f && Clock() >= ControlUntil &&
                 GetCharacterMovement()->IsMovingOnGround() && !HasHardControl())
            Enter(M::GetUp);
        else if (Action.Motion == M::GetUp && Frame >= 190.f && Clock() >= ControlUntil && !HasHardControl())
            Enter(M::Idle);
    }
    UpdatePlayback(DeltaSeconds);
    UpdateShotVolumes();
    if (Action.Motion == M::Whirlwind) UpdateWake();
}

float APriestessGuardLord::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer)
{
    if (!HasAuthority() || IsMonsterDead() || Damage <= 0.f) return 0.f;
    if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorController, Causer))
        Damage = Health;
    else
    {
        const UDamageType* Type = Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
        Damage = CombatFormulaRuntime::MitigateMonster(this, Damage, Type, Causer);
    }
    if (Damage <= 0.f) return 0.f;
    const float Applied = FMath::Min(Health, Damage);
    Health -= Applied;
    const bool Lethal = Health <= 0.f;
    Super::TakeDamage(Applied, Event, InstigatorController, Causer);
    if (!Lethal)
    {
        if (!IsMonsterDead())
        {
            Combat->ReceiveHit(Applied, InstigatorController ? InstigatorController->GetPawn().Get() : Cast<APawn>(Causer),
                               MonsterToughness::FormOf(Event.DamageTypeClass));
            // A full flinch already carries this blow on its playback clock.
            if (Applied > 0.f && !IsMonsterDead() && Action.Motion != EPriestessMotion::Hit &&
                Action.Motion != EPriestessMotion::Knockdown && Action.Motion != EPriestessMotion::Stun)
                EmitGuardHurt();
        }
        return Applied;
    }
    Enter(EPriestessMotion::Dead);
    PursuitTarget.Reset();
    if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
    SetLifeSpan(18.f);
    ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorController, this);
    ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorController, this, ExperienceReward);
    return Applied;
}
