#include "PriestessGuardLord.h"
#include "PriestessGuardAnimInstance.h"
#include "PriestessGuardTracks.inl"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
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
    constexpr TCHAR Root[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/");
    constexpr TCHAR Mesh[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Mesh/SK_PG_Guard_Halberd.SK_PG_Guard_Halberd");
    constexpr TCHAR WakePath[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/FX/SM_PG_WhirlwindWake.SM_PG_WhirlwindWake");
    constexpr TCHAR WindPath[] = TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/FX/M_PG_Whirlwind.M_PG_Whirlwind");
    constexpr const TCHAR* Names[] = {
        TEXT("Idle"), TEXT("Walk"), TEXT("Run"), TEXT("IdleToWalk"), TEXT("WalkToIdle"), TEXT("WalkToRun"), TEXT("RunToWalk"),
        TEXT("Thrust"), TEXT("Sweep"), TEXT("Chop"), TEXT("ChargeThrust"), TEXT("Whirlwind"),
        TEXT("Hit"), TEXT("HitToStun"), TEXT("StunIn"), TEXT("Stun"), TEXT("StunOut"), TEXT("StunToDown"), TEXT("Knockdown"), TEXT("GetUp")
    };
    static_assert(UE_ARRAY_COUNT(Names) == int32(M::Dead));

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
    static_assert(uint8(EPriestessMotion::Dead) < 32);
    uint8 Code = Ar.IsLoading() ? 0 : uint8(Motion);
    Ar.SerializeBits(&Code, 5);
    Ar << Serial << Started;
    if (Code > uint8(EPriestessMotion::Dead) || !FMath::IsFinite(Started))
    {
        Success = false;
        return false;
    }
    Motion = EPriestessMotion(Code);
    Success = true;
    // A late peer may not have seen the previous hit. Keep both peers on the same clip and phase.
    uint8 Bridge = bReactionBridge ? 1 : 0;
    if (Motion == EPriestessMotion::Stun || Motion == EPriestessMotion::Knockdown)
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
    for (const TCHAR* Suffix : PriestessTracks::Names)
        Out.AddUnique(FSoftObjectPath(PriestessTracks::ClipPath(Suffix)));
    Out.AddUnique(FSoftObjectPath(PriestessTracks::WakePath));
    Out.AddUnique(FSoftObjectPath(PriestessTracks::WindPath));
}

APriestessGuardLord::APriestessGuardLord(const FObjectInitializer& Initializer)
    : Super(Initializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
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
    // R9 has no independent physics asset. Keep the damage trace on the capsule.
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    GetMesh()->SetRelativeLocationAndRotation(FVector(0,0,-PriestessTracks::FeetOffset), FRotator(0,-90,0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetCanEverAffectNavigation(false);
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    GetMesh()->bEnableUpdateRateOptimizations = true;
    bUseControllerRotationYaw = false;
    auto* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = true;
    Move->RotationRate = FRotator(0,450,0);
    Move->MaxWalkSpeed = 540.79f;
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
    if (GetNetMode() != NM_DedicatedServer)
    {
        GetMesh()->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr, MeshPath()));
        for (const TCHAR* Suffix : PriestessTracks::Names)
            Clips.Add(LoadObject<UAnimSequence>(nullptr, *PriestessTracks::ClipPath(Suffix)));
        GetMesh()->SetAnimInstanceClass(UPriestessGuardAnimInstance::StaticClass());
        Wake->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, PriestessTracks::WakePath));
        Wind = Wake->CreateDynamicMaterialInstance(0, LoadObject<UMaterialInterface>(nullptr, PriestessTracks::WindPath));
    }
    OnRep_Action();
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
    const int32 Index = int32(Motion == EPriestessMotion::Dead ? EPriestessMotion::Knockdown : Motion);
    return Clips.IsValidIndex(Index) ? Clips[Index].Get() : nullptr;
}

void APriestessGuardLord::OnRep_Action()
{
    GetCharacterMovement()->bOrientRotationToMovement = Action.Motion == EPriestessMotion::Idle;
    if (Action.Motion == EPriestessMotion::Dead)
    {
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            Contacts->UnregisterEntity(this);
    }
    UpdateWake();
}

void APriestessGuardLord::Enter(EPriestessMotion Motion, float OffsetSeconds)
{
    Action.bReactionBridge = (Action.Motion == EPriestessMotion::Hit && Motion == EPriestessMotion::Stun)
        || (Action.Motion == EPriestessMotion::Stun && Motion == EPriestessMotion::Knockdown);
    Action.Motion = Motion;
    Action.Started = Clock() - OffsetSeconds;
    Action.Heading = Motion == EPriestessMotion::Whirlwind ? GetActorRotation().Yaw : 0.f;
    Action.WakeOrigin = Motion == EPriestessMotion::Whirlwind ? GetActorLocation() : FVector::ZeroVector;
    Action.BlockedFrame = -1.f;
    ++Action.Serial;
    LastFrame = 0.f;
    bStopped = false;
    HitVictims.Reset();
    if (!PriestessTracks::Track(Motion)) StrikeTarget.Reset();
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
    // World-space ribbon. Network smoothing of the capsule must not drag its history.
    FVector Origin = Action.WakeOrigin;
    if (Action.BlockedFrame >= 0.f && Frame > Action.BlockedFrame)
    {
        // The remaining authored travel is cancelled at contact, but the pelvis keeps turning.
        const float Cancelled = PriestessTracks::Whirlwind.Distance(Frame) -
                                PriestessTracks::Whirlwind.Distance(Action.BlockedFrame);
        Origin -= FRotator(0,Action.Heading,0).Vector() * Cancelled;
    }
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
    if (IsMonsterBusy()) return;
    const APawn* Target = PursuitTarget.Get();
    const bool Close = Target && !bReturning && FVector::DistSquared2D(GetActorLocation(), Target->GetActorLocation()) < FMath::Square(295.f);
    GetCharacterMovement()->MaxWalkSpeed = Close || (!Target && !bReturning) ? 103.33f : 540.79f;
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
        const float MaxLead = Motion == M::Whirlwind ? 220.f : Motion == M::Sweep ? 65.f : 115.f;
        Point = MonsterSpellAim::PredictTargetPosition(this, Target, Remaining, MaxLead, .88f);
    }
    if (!Point.Equals(Direct, 1.) && !MonsterSpellAim::ClearSegment(this, Target, Origin, Point)) return Direct;
    return Point;
}

EPriestessMotion APriestessGuardLord::SelectStrike(APawn* Target) const
{
    using M = EPriestessMotion;
    if (!HasAuthority() || IsMonsterBusy() || Clock() < AttackReady || !GetCharacterMovement()->IsMovingOnGround()
        || !IsValid(Target) || !MonsterTargeting::IsLivingOpponent(Target)) return M::Idle;
    const FVector From = GetActorLocation();
    const FVector Delta = Target->GetActorLocation() - From;
    const float Range = Delta.Size2D();
    if (Range > 850.f || FMath::Abs(Delta.Z) > GetMonsterVerticalTolerance()) return M::Idle;
    const FVector Dir = Delta.GetSafeNormal2D();
    const float Facing = GetActorForwardVector() | Dir;
    if (Range >= 595.f && Clock() >= ChargeReady && Facing > .92f && FMath::Abs(Delta.Z) < 80.f && HasMonsterCloseSight(Target))
    {
        const FVector Intercept = Lead(Target, M::ChargeThrust, 0.f) - From;
        if (Intercept.Size2D() >= 565.f && Intercept.Size2D() <= 870.f &&
            (GetActorForwardVector() | Intercept.GetSafeNormal2D()) > .88f)
            return M::ChargeThrust;
    }
    if (Range > 435.f || !HasMonsterCloseSight(Target)) return M::Idle;
    const float SideSpeed = FMath::Abs(Target->GetVelocity() | FVector(-Dir.Y,Dir.X,0));
    if (Clock() >= SpinReady)
    {
        if (Range >= 200.f && Facing > .65f) return M::Whirlwind;
        if (Range < 200.f)
        {
            TArray<APawn*> Nearby;
            MonsterTargeting::GatherAreaOpponents(GetWorld(), From, 225.f, Nearby);
            for (APawn* Other : Nearby)
                if (Other != Target && IsValid(Other) && MonsterTargeting::IsLivingOpponent(Other) && HasMonsterCloseSight(Other))
                    return M::Whirlwind;
        }
    }
    if (Range > 211.f || Facing < .38f) return M::Idle;
    if (Range <= 166.f && (SideSpeed >= 115.f || Facing < .79f || (Range < 128.f && LastRegular != M::Sweep)))
        return M::Sweep;
    if (Facing < .78f) return M::Idle;
    if (Range < 188.f && (LastRegular == M::Thrust || (SideSpeed < 95.f && LastRegular != M::Chop)))
        return M::Chop;
    return M::Thrust;
}

bool APriestessGuardLord::CanMonsterAttack(APawn* Target) const
{
    return SelectStrike(Target) != EPriestessMotion::Idle;
}

bool APriestessGuardLord::TryStartMonsterAttack(APawn* Target)
{
    using M = EPriestessMotion;
    const M Choice = SelectStrike(Target);
    if (Choice == M::Idle) return false;
    const double Now = Clock();
    StrikeTarget = Target;
    if (Choice == M::Whirlwind) SpinReady = Now + WhirlwindCooldown;
    else if (Choice == M::ChargeThrust) ChargeReady = Now + ChargeCooldown;
    else LastRegular = Choice;
    // Charge starts on the run's right plant. Limit the initial correction, then steer only before release.
    AimAt(Lead(Target, Choice, 0.f), Choice == M::ChargeThrust ? 12.f : 5.f);
    Enter(Choice);
    return true;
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
            Distance = Contacts->ClampMeleeLungeDelta(this, Body, Dir, Distance, 2.f);
        }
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
    const float Factor = Motion == M::Whirlwind ? .98f : Motion == M::ChargeThrust ? 2.05f :
        Motion == M::Chop ? 1.67f : Motion == M::Thrust ? 1.18f : 1.04f;
    const float Damage = MonsterDamageBalance::Limit(PhysicalAttack * Factor, 95.f);
    const uint16 Serial = Action.Serial;
    for (APawn* Victim : Victims)
    {
        if (!IsValid(Victim) || HitVictims.Contains(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
        const APawn* Body = MonsterTargeting::ContactBody(Victim);
        if (!IsValid(Body)) continue;
        float Radius = 0, Half = 0;
        Body->GetSimpleCollisionCylinder(Radius, Half);
        const FVector Center = Body->GetActorLocation();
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
        UGameplayStatics::ApplyPointDamage(Victim, Damage, Direction, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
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
    const float Lock = Action.Motion == M::Whirlwind ? 16.f : float(Info.Release);
    const float To = FMath::Min(Lock, End);
    if (LastFrame < To && IsValid(Target) && MonsterTargeting::IsLivingOpponent(Target) && HasMonsterCloseSight(Target))
    {
        const float TurnRate = Action.Motion == M::ChargeThrust ? 75.f : 310.f;
        AimAt(Lead(Target, Action.Motion, To), TurnRate * (To - LastFrame) / Hz);
        if (To == Lock && Action.Motion == M::Whirlwind)
        {
            Action.Heading = GetActorRotation().Yaw;
            ForceNetUpdate();
        }
    }
    // Share one bounded broadphase query across both collision and damage substeps.
    TArray<APawn*> Nearby;
    const float Travel = Info.Distance(End) - Info.Distance(LastFrame);
    if ((!bStopped && Travel > 0.f) || (End >= Info.Start && LastFrame < Info.EndHit))
        MonsterTargeting::GatherAreaOpponents(GetWorld(), GetActorLocation(), 390.f + Travel, Nearby);
    float Prev = LastFrame;
    for (int32 I = FMath::FloorToInt(Prev) + 1; I <= FMath::CeilToInt(End); ++I)
    {
        const float T = FMath::Min(float(I), End);
        if (Info.Travel && !bStopped)
        {
            MoveStrike(Info.Distance(T) - Info.Distance(Prev), Nearby);
            if (Action.Serial != Serial) return;
            if (bStopped && Action.Motion == M::Whirlwind)
            {
                Action.BlockedFrame = T;
                ForceNetUpdate();
            }
        }
        if (I <= End && I >= Info.Start && I <= Info.EndHit)
            ApplyBlade(I, GetActorLocation() - FVector(0,0,FeetOffset), Nearby);
        if (Action.Serial != Serial) return;
        Prev = T;
    }
    LastFrame = End;
    // Use the authored recovery gate only if pursuit needs to resume. Preserve the full idle finish in range.
    const bool Resume = End >= Info.Recoverable && IsValid(Target) && FVector::Dist2D(Target->GetActorLocation(), GetActorLocation()) > 220.f;
    if (End >= Info.End || Resume)
    {
        AttackReady = Clock() + (Info.End - End) / Hz + .18;
        Enter(M::Idle);
    }
}

void APriestessGuardLord::CancelMonsterAttack()
{
    if (HasAuthority() && PriestessTracks::Track(Action.Motion)) Enter(EPriestessMotion::Idle);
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
        if (Wake->IsVisible()) UpdateWake();
        return;
    }
    if (HasAuthority())
    {
        const float Frame = ActionTime() * PriestessTracks::Hz;
        if (PriestessTracks::Track(Action.Motion))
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
            Combat->ReceiveHit(Applied, InstigatorController ? InstigatorController->GetPawn().Get() : Cast<APawn>(Causer),
                               MonsterToughness::FormOf(Event.DamageTypeClass));
        return Applied;
    }
    const float DownTime = Action.Motion == EPriestessMotion::Knockdown ? ActionTime() : 0.f;
    Enter(EPriestessMotion::Dead, DownTime);
    PursuitTarget.Reset();
    if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
    SetLifeSpan(18.f);
    ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorController, this);
    ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorController, this, ExperienceReward);
    return Applied;
}
