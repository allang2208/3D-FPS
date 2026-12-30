#include "AbyssalChoirMatriarch.h"
#include "MonsterMeleeFootwork.h"

#include "FatZombieAnimInstance.h"
#include "FleshHandMonster.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/ConstructorHelpers.h"

namespace Choir
{
    constexpr TCHAR Body[] = TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Meshes/SK_Choir_V2.SK_Choir_V2");
    // Frame zero is the start of the 60 Hz clip. Give up tracking as the
    // hindquarters drive forward, before the jaw or wrist crosses the target.
    struct FStrike
    {
        const TCHAR* Clip;
        int32 LaunchFrame;
        int32 ContactFrame;
        int32 EndFrame;
    };
    // Meet the target on the forward pass. Jaw closure and cross-body
    // follow-through continue after this one authoritative contact.
    constexpr FStrike Bite = { TEXT("Bite_V3"), 12, 20, 62 };
    constexpr FStrike Rake = { TEXT("Rake_V4"), 14, 25, 70 };
    constexpr const TCHAR* RightRakeClip = TEXT("RakeRight_V4");
    constexpr bool IsRake(EChoirAction Action)
    {
        return Action == EChoirAction::Rake || Action == EChoirAction::RakeRight;
    }
    constexpr float SampleRate = 60.f;
    // Miner spacing in cm. Scale a strike's base exactly once, never the
    // projectile flight distances or the capsule radii.
    constexpr float StartInset = 10.f;
    constexpr float ContactGrace = 30.f;
    constexpr float MaxFootDelta = 145.f;
    constexpr const TCHAR* Names[] = { TEXT("Idle"), TEXT("Alert"), Bite.Clip, Rake.Clip,
        TEXT("Hit"), TEXT("Stagger"), TEXT("Stun"), TEXT("Death_V2"), RightRakeClip, TEXT("Sonic_V1"), TEXT("WingVolley_V3"),
        TEXT("Walk"), TEXT("Run"), TEXT("PivotL"), TEXT("PivotR") };
    FString Path(const TCHAR* Clip)
    {
        return FString::Printf(TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Animations/A_Choir_%s.A_Choir_%s"), Clip, Clip);
    }
}

AAbyssalChoirMatriarch::AAbyssalChoirMatriarch(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    Tags.Add(TEXT("Enemy"));
    Tags.Add(TEXT("Boss"));
    Tags.Add(TEXT("AbyssalChoirMatriarch"));
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    static ConstructorHelpers::FClassFinder<AMonsterAIController> Brain(TEXT("/Game/Monsters/AI/BP_MonsterAIController"));
    AIControllerClass = Brain.Succeeded() ? Brain.Class.Get() : AMonsterAIController::StaticClass();
    bUseControllerRotationYaw = false;
    UCapsuleComponent* Cap = GetCapsuleComponent();
    Cap->InitCapsuleSize(225.f,225.f);
    Cap->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
    Cap->SetCollisionResponseToChannel(ECC_Camera,ECR_Ignore);
    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (auto* MonsterMove = Cast<UMonsterCharacterMovementComponent>(Move))
    {
        MonsterMove->ConfigureWideBodyStairs(225.f, 450.f);
    }
    else
    {
        Move->GetNavAgentPropertiesRef().AgentRadius = 225.f;
        Move->GetNavAgentPropertiesRef().AgentHeight = 450.f;
        Move->GetNavAgentPropertiesRef().AgentStepHeight = 40.f;
        Move->MaxStepHeight = 40.f;
    }
    Move->MaxWalkSpeed = WalkSpeed;
    Move->MaxAcceleration = 880.f;
    Move->BrakingDecelerationWalking = 1120.f;
    Move->bOrientRotationToMovement = true;
    Move->RotationRate = FRotator(0.f,112.f,0.f);
    Move->GetNavMovementProperties()->bUseAccelerationForPaths = true;
    auto* Body = GetMesh();
    Body->SetRelativeLocationAndRotation(FVector(0,0,-225),FRotator(0,-90,0));
    Body->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Body->SetCollisionObjectType(ECC_Pawn);
    Body->SetCollisionResponseToAllChannels(ECR_Ignore);
    Body->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    Body->SetCollisionResponseToChannel(ECC_WorldDynamic,ECR_Block);
    Body->SetGenerateOverlapEvents(false);
    Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    BaseEyeHeight = 74.f;
    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("MonsterCombat"));
    Status = CreateDefaultSubobject<UCombatStatusFormula>(TEXT("CombatStatus"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    Corpse = CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("Corpse"));
    Corpse->bAllowClientPresentation = true;
}

void AAbyssalChoirMatriarch::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bVisual)
{
    // Dedicated servers also need the current bone transforms for the combat bodies.
    Out.AddUnique(FSoftObjectPath(Choir::Body));
    if (bVisual)
    {
        GatherSonicAssets(Out);
        GatherVolleyAssets(Out);
    }
    for (const TCHAR* Clip : Choir::Names) Out.AddUnique(FSoftObjectPath(Choir::Path(Clip)));
}

void AAbyssalChoirMatriarch::BeginPlay()
{
    Super::BeginPlay();
    HomeLocation = GetActorLocation();
    PreviousYaw = GetActorRotation().Yaw;
    auto* Body = LoadObject<USkeletalMesh>(nullptr,Choir::Body);
    if (!Body)
    {
        UE_LOG(LogTemp,Error,TEXT("Choir mesh unavailable: %s"),Choir::Body);
        if (HasAuthority()) Destroy();
        return;
    }
    GetMesh()->SetSkeletalMesh(Body);
    if (!HasAuthority())
    {
        // Only the server needs the offscreen hit bodies continuously evaluated.
        GetMesh()->bEnableUpdateRateOptimizations=true;
        GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    }
    GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    for (const TCHAR* Clip : Choir::Names)
        Clips.Add(FName(Clip),LoadObject<UAnimSequence>(nullptr,*Choir::Path(Clip)));
    if (GetNetMode()!=NM_DedicatedServer)
    {
        PrepareSonic();
        PrepareVolley();
    }
    if (HasAuthority())
    {
        Health = MaxHealth;
        MonsterToughnessProfiles::Apply(this,Rank);
        Combat->RegisterInterruptHandler([this](float Seconds){ Interrupt(Seconds); });
    }
    if (IsDead()) StartDeathPresentation();
    Present(FMath::Max(0.f,float(Now()-Clock.Start)),0.f);
}

void AAbyssalChoirMatriarch::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAbyssalChoirMatriarch,Health);
    DOREPLIFETIME(AAbyssalChoirMatriarch,Clock);
}

double AAbyssalChoirMatriarch::Now() const
{
    const auto* GS = GetWorld()->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

void AAbyssalChoirMatriarch::StopTravel()
{
    if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->StopMovement();
    GetCharacterMovement()->StopMovementImmediately();
}

void AAbyssalChoirMatriarch::Enter(EChoirAction Action,float Duration)
{
    if (!HasAuthority() || IsDead()) return;
    if (Clock.Action==EChoirAction::Sonic) StopCall();
    if (Clock.Action==EChoirAction::WingVolley) StopVolley();
    Clock.bAimLocked=false;
    Clock.Action = Action;
    Clock.Start = Now();
    Clock.Duration = Duration;
    ++Clock.Serial;
    bDidContact = false;
    if (Action!=EChoirAction::Bite && !Choir::IsRake(Action) && Action!=EChoirAction::Sonic &&
        Action!=EChoirAction::WingVolley) AttackTarget.Reset();
    if (Action != EChoirAction::Free) StopTravel();
    if (Action == EChoirAction::Death) StartDeathPresentation();
    ForceNetUpdate();
}

void AAbyssalChoirMatriarch::OnRep_Clock()
{
    // A relevance gap can skip Free and deliver the same spell twice.
    // A lock correction within one serial must NOT restart its voice or lanes.
    if (ReceivedFXSerial!=Clock.Serial)
    {
        ReceivedFXSerial=Clock.Serial;
        StopCall();
        StopVolley();
    }
    if (IsDead() && HasActorBegunPlay()) StartDeathPresentation();
}

bool AAbyssalChoirMatriarch::HardControl() const
{
    return Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned() || Combat->StunSecondsRemaining()>0.f;
}

bool AAbyssalChoirMatriarch::IsControlled() const
{
    return Clock.Action == EChoirAction::Hit || Clock.Action == EChoirAction::Stagger ||
        Clock.Action == EChoirAction::Stun || HardControl();
}

void AAbyssalChoirMatriarch::Interrupt(float Seconds)
{
    if (!HasAuthority() || IsDead() || Seconds<=0.f) return;
    const float Left = IsControlled() ? FMath::Max(0.f, Clock.Duration-float(Now()-Clock.Start)) : 0.f;
    const float Duration = FMath::Max(Seconds,Left);
    Enter(HardControl() ? EChoirAction::Stun : (Duration>=.65f ? EChoirAction::Stagger : EChoirAction::Hit),Duration);
    NextAttack = FMath::Max(NextAttack,Now()+Duration+.15);
    Combat->BeginReaction(Duration);
}

void AAbyssalChoirMatriarch::SetCombatTarget(APawn* Target)
{
    if (!HasAuthority() || bAwake || IsBusy() || HardControl() || !IsValid(Target)) return;
    if (!MonsterTargeting::IsLivingOpponent(Target) || !MonsterSpellAim::ClearSegment(this,Target,GetPawnViewLocation(),Target->GetActorLocation())) return;
    bAwake = true;
    Enter(EChoirAction::Alert,108.f/60.f);
}

void AAbyssalChoirMatriarch::ReachedHome()
{
    if (!HasAuthority() || IsDead() || IsBusy()) return;
    Health = MaxHealth;
    bAwake = bChasing = false;
    NextAttack = NextRake = 0.;
    NextCall = NextVolley = 0.;
    bLastRakeWasRight = true;
    ForceNetUpdate();
}

void AAbyssalChoirMatriarch::SetLocomotion(bool bMoving,bool bReturning)
{
    bChasing = bMoving && !bReturning && bAwake;
}

void AAbyssalChoirMatriarch::FaceTarget(APawn* Target,float Delta)
{
    if (!HasAuthority() || IsDead() || !IsValid(Target) || IsControlled()) return;
    FacePoint(Target->GetActorLocation(),Delta);
}

void AAbyssalChoirMatriarch::FacePoint(const FVector& Point,float Delta)
{
    const float Desired = (Point-GetActorLocation()).Rotation().Yaw;
    // A bite can start at 50 degrees but its hit cone is only 36 degrees.
    // Keep the free turn rate during its short tracking phase, then lock.
    const float Yaw = FMath::FixedTurn(GetActorRotation().Yaw,Desired,Delta*(IsBusy()&&Clock.Action!=EChoirAction::Bite?67.f:105.f));
    SetActorRotation(FRotator(0.f,Yaw,0.f));
}

bool AAbyssalChoirMatriarch::HasMeleeSight(const APawn* Victim) const
{
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ChoirMeleeSight),true,this);
    Params.AddIgnoredActor(Victim);
    Params.AddIgnoredActor(MonsterTargeting::ContactBody(Victim));
    TArray<AActor*> Attached;
    Victim->GetAttachedActors(Attached,true,true);
    Params.AddIgnoredActors(Attached);
    const FVector Feet=GetNavAgentLocation();
    const FVector Aim=Victim->GetActorLocation();
    // Miner chest/eye heights measured from the ground. Always trace from
    // inside this large capsule, even if an animated claw is through a wall.
    return !RangedAttackQuery::LineTraceTest(GetWorld(),this,Feet+FVector(0,0,140),Aim,ECC_Visibility,Params) ||
           !RangedAttackQuery::LineTraceTest(GetWorld(),this,Feet+FVector(0,0,168),Aim,ECC_Visibility,Params);
}

bool AAbyssalChoirMatriarch::InMeleeArc(const APawn* Victim,float Reach,float CosLimit) const
{
    if (!IsValid(Victim) || Victim==this || !MonsterTargeting::IsLivingOpponent(Victim)) return false;
    const FVector To = Victim->GetActorLocation()-GetActorLocation();
    if (To.SizeSquared2D()>FMath::Square(Reach) ||
        FMath::Abs(Victim->GetNavAgentLocation().Z-GetNavAgentLocation().Z)>Choir::MaxFootDelta ||
        FVector::DotProduct(To.GetSafeNormal2D(),GetActorForwardVector())<CosLimit) return false;
    return HasMeleeSight(Victim);
}

bool AAbyssalChoirMatriarch::InRangedArc(const APawn* Victim,float Reach,float CosLimit,float BelowCentre,float HeightLimit) const
{
    const FVector Origin=GetActorLocation()-FVector(0,0,BelowCentre);
    const FVector To=Victim->GetActorLocation()-Origin;
    const bool bFarRanged = To.SizeSquared2D() > FMath::Square(500.f);
    const float MaxFoot = bFarRanged ? 340.f : Choir::MaxFootDelta;
    // Ramps may change the feet delta. The projectile still has to reach
    // the target's body at its actual flight height on flat ground or slopes.
    return To.SizeSquared2D()<=FMath::Square(Reach) && FMath::Abs(To.Z)<=HeightLimit &&
        FMath::Abs(Victim->GetNavAgentLocation().Z-GetNavAgentLocation().Z)<=MaxFoot &&
        FVector::DotProduct(To.GetSafeNormal2D(),GetActorForwardVector())>=CosLimit &&
        MonsterSpellAim::ClearSegment(this,Victim,Origin,Victim->GetActorLocation());
}

bool AAbyssalChoirMatriarch::RakeReady() const
{
    return Now()>=NextRake && Clips.FindRef(Choir::Rake.Clip) && Clips.FindRef(Choir::RightRakeClip);
}

float AAbyssalChoirMatriarch::AvailableMeleeReach() const
{
    const float Bite=Clips.FindRef(Choir::Bite.Clip)?BiteReach:0.f;
    return MonsterCombatTuning::AttackDistance(RakeReady()?FMath::Max(Bite,RakeReach):Bite);
}

float AAbyssalChoirMatriarch::CombatStoppingRange() const
{
    return FMath::Max(GetSimpleCollisionRadius(),AvailableMeleeReach()-(Now()>=NextAttack?40.f:35.f));
}

bool AAbyssalChoirMatriarch::ShouldHoldForMelee(const APawn* Victim,float& OutStop) const
{
    OutStop=CombatStoppingRange();
    if (!IsValid(Victim)) return false;
    const double Distance=FVector::Dist2D(GetActorLocation(),Victim->GetActorLocation());
    const bool bCooling=Now()<NextAttack;
    const float Hold=OutStop+(bCooling&&!bChasing?30.f:0.f);
    if (FMath::Abs(Victim->GetNavAgentLocation().Z-GetNavAgentLocation().Z)>Choir::MaxFootDelta ||
        (Distance<=Hold && !HasMeleeSight(Victim)))
    {
        // Keep looking for an approach instead of idling at attack distance behind cover.
        OutStop=GetSimpleCollisionRadius()+Victim->GetSimpleCollisionRadius()+10.f;
        return false;
    }
    return Distance<=Hold;
}

EChoirAction AAbyssalChoirMatriarch::ChooseAttack(APawn* Victim) const
{
    if (!HasAuthority() || !IsValid(Victim) || Victim==this || IsBusy() || HardControl() ||
        Now()<NextAttack || !GetCharacterMovement()->IsMovingOnGround() ||
        !MonsterTargeting::IsLivingOpponent(Victim)) return EChoirAction::Free;

    const double Distance=FVector::Dist2D(GetActorLocation(),Victim->GetActorLocation());
    const float BiteStart=MonsterCombatTuning::AttackDistance(BiteReach)-Choir::StartInset;
    const float RakeStart=MonsterCombatTuning::AttackDistance(RakeReach)-Choir::StartInset;
    const bool bCanBite=Clips.FindRef(Choir::Bite.Clip)!=nullptr;
    const bool bCanRake=RakeReady();
    const bool bBite=Distance<=BiteStart && bCanBite;
    const bool bRake=Distance<=RakeStart && bCanRake;
    // A wall's near face, not the player behind it, determines which strike
    // will connect. Never borrow the longer sweep's reach for a bite.
    const bool bWallRake=bCanRake && IceWallCombat::BlockingWall(this,Victim,RakeStart,.64f);
    if (!bWallRake && bCanBite && (!bCanRake || BiteStart>RakeStart) &&
        IceWallCombat::BlockingWall(this,Victim,BiteStart,.72f)) return EChoirAction::Bite;
    if (bWallRake || bBite || bRake)
    {
        const bool bSweep=bWallRake || (bRake && (!bBite || Now()>NextAttack+2. || Health<MaxHealth*.75f));
        if (!bWallRake && !InMeleeArc(Victim,bSweep?RakeStart:BiteStart,.64f)) return EChoirAction::Free;
        if (!bSweep) return EChoirAction::Bite;
        const double Lateral=FVector::DotProduct(Victim->GetActorLocation()-GetActorLocation(),GetActorRightVector());
        const bool bRight=FMath::Abs(Lateral)<=5. ? !bLastRakeWasRight : Lateral>0.;
        return bRight?EChoirAction::RakeRight:EChoirAction::Rake;
    }
    if (CanVolley(Victim)) return EChoirAction::WingVolley;
    if (CanCall(Victim)) return EChoirAction::Sonic;
    return EChoirAction::Free;
}

bool AAbyssalChoirMatriarch::CanAttackTarget(APawn* Victim) const
{
    return ChooseAttack(Victim)!=EChoirAction::Free;
}

bool AAbyssalChoirMatriarch::TryStartAttack(APawn* Victim)
{
    const EChoirAction Action=ChooseAttack(Victim);
    if (Action==EChoirAction::Free) return false;
    if (Action==EChoirAction::WingVolley)
    {
        BeginVolley(Victim);
        return true;
    }
    if (Action==EChoirAction::Sonic)
    {
        AttackTarget=Victim;
        LastCallAge=0.f;
        ReachedByCall.Reset();
        Enter(EChoirAction::Sonic,180.f/Choir::SampleRate);
        NextCall=Clock.Start+SonicCooldown;
        NextAttack=Clock.Start+Clock.Duration+AttackInterval;
        return true;
    }
    const bool bSweep=Choir::IsRake(Action);
    if (bSweep) bLastRakeWasRight=Action==EChoirAction::RakeRight;
    AttackTarget = Victim;
    const auto& Strike=bSweep?Choir::Rake:Choir::Bite;
    Enter(Action,Strike.EndFrame/Choir::SampleRate);
    NextAttack = Clock.Start+Clock.Duration+AttackInterval;
    if (bSweep) NextRake=Clock.Start+RakeCooldown;
    return true;
}

void AAbyssalChoirMatriarch::Contact(bool bRake)
{
    if (!HasAuthority()) return;
    const auto* AI = Cast<AMonsterAIController>(GetController());
    if (!AI || !AI->bDecisionEnabled || !AttackTarget.IsValid()) return;
    const uint16 Token=Clock.Serial;
    const float SweepSign=Clock.Action==EChoirAction::RakeRight?-1.f:1.f;
    TArray<APawn*> Victims;
    const float Reach=MonsterCombatTuning::AttackDistance(bRake?RakeReach:BiteReach)+Choir::ContactGrace;
    if (IceWallCombat::ApplyMelee(this, AttackTarget.Get(), Reach, bRake ? RakeDamage : BiteDamage, bRake ? 0.18f : 0.72f))
    {
        return;
    }
    if (bRake) MonsterTargeting::GatherAreaOpponents(GetWorld(),GetActorLocation(),Reach+180.f,Victims);
    Victims.AddUnique(AttackTarget.Get());
    for (APawn* Victim : Victims)
    {
        if (Clock.Serial!=Token || HardControl()) break;
        if (!InMeleeArc(Victim,Reach,bRake?.18f:.81f)) continue;
        const FVector Dir=(Victim->GetActorLocation()-GetActorLocation()).GetSafeNormal();
        FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),Victim->GetActorLocation(),-Dir);
        Hit.TraceStart=GetActorLocation();
        Hit.TraceEnd=Victim->GetActorLocation();
        // Both attacks enter physical defence, dodge and parry exactly once.
        const float Accepted=UGameplayStatics::ApplyPointDamage(Victim,bRake?RakeDamage:BiteDamage,Dir,Hit,
            GetController(),this,UEnemyMeleeDamage::StaticClass());
        if (!bRake || Accepted<=0.f || RakePushCM<=0.f || Clock.Serial!=Token ||
            !MonsterTargeting::IsLivingOpponent(Victim) || CombatControl::IsImmune(Victim) ||
            Victim->ActorHasTag(TEXT("KnockbackImmune"))) continue;
        // Push away even at the edge of the fan, with a lateral component
        // in the direction the striking claw is travelling.
        const FVector Away=Dir.GetSafeNormal2D();
        const FVector Push=(Away+FVector::CrossProduct(FVector::UpVector,Away)*(.35f*SweepSign)).GetSafeNormal2D();
        if (auto* PlayerMove=Victim->FindComponentByClass<UFPSCharacterMovementComponent>())
            PlayerMove->ApplyImpactPush(Push,RakePushCM);
        else if (auto* VictimCombat=Victim->FindComponentByClass<UMonsterCombatComponent>())
            VictimCombat->ReceiveDirectedKnockback(this,Push,RakePushCM);
        else
            UFleshHandPushComponent::Apply(Cast<ACharacter>(Victim),Push,RakePushCM);
    }
}

void AAbyssalChoirMatriarch::TickAuthority(float Age,float Delta)
{
    const EChoirAction Action=Clock.Action;
    auto* Move=GetCharacterMovement();
    Move->MaxWalkSpeed=Status->BlocksMovement()?0.f:(bChasing?RunSpeed:WalkSpeed)*Status->MovementMultiplier();
    if (HardControl())
    {
        if (Action!=EChoirAction::Stun) Enter(EChoirAction::Stun);
        return;
    }
    if (Action==EChoirAction::Free) return;
    if (Action==EChoirAction::WingVolley)
    {
        AdvanceVolley(Age,Delta);
        return;
    }
    if (Action==EChoirAction::Sonic)
    {
        AdvanceCall(Age,Delta);
        return;
    }
    if (Choir::IsRake(Action) || Action==EChoirAction::Bite)
    {
        const bool bRake=Choir::IsRake(Action);
        const auto& Strike=bRake?Choir::Rake:Choir::Bite;
        APawn* Victim=AttackTarget.Get();
        if (!bDidContact)
        {
            if (!IsValid(Victim) || !MonsterTargeting::IsLivingOpponent(Victim))
            {
                Enter(EChoirAction::Free);
                return;
            }
            const float TrackDelta=FMath::Min(Delta,Strike.LaunchFrame/Choir::SampleRate-(Age-Delta));
            if (TrackDelta>0.f && HasMeleeSight(Victim)) FaceTarget(Victim,TrackDelta);
            MonsterMeleeSpacing::Beat(this, Victim, Age-Delta, Age, Strike.ContactFrame/Choir::SampleRate, MonsterMeleeSpacing::EStep::Heavy);
            if (Age>=Strike.ContactFrame/Choir::SampleRate)
            {
                bDidContact=true;
                const uint16 Token=Clock.Serial;
                Contact(bRake);
                if (Token!=Clock.Serial) return;
            }
        }
    }
    if (Age>=Clock.Duration)
    {
        const bool bReaction=IsControlled();
        Enter(EChoirAction::Free);
        if (bReaction) Combat->FinishReaction();
    }
}

void AAbyssalChoirMatriarch::Present(float Age,float Delta)
{
    if (bCorpseStarted) return;
    auto* Anim=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
    if (!Anim) return;
    const float Yaw=GetActorRotation().Yaw;
    const float Turn=FMath::FindDeltaAngleDegrees(PreviousYaw,Yaw);
    PreviousYaw=Yaw;
    const float Speed=GetVelocity().Size2D();
    SmoothedSpeed=FMath::FInterpTo(SmoothedSpeed,Speed,Delta,13.f);
    MovingYaw=FMath::FInterpTo(MovingYaw,Turn/FMath::Max(.001f,Delta),Delta,14.f);
    FName Key(Choir::Names[static_cast<uint8>(Clock.Action)]);
    bool bLoop=false;
    float Sample=Age;
    if (Clock.Action==EChoirAction::Free)
    {
        bLoop=true;
        if (SmoothedSpeed>(PresentedClip==TEXT("Walk")||PresentedClip==TEXT("Run")?6.f:18.f))
        {
            // Keep gait hysteresis proportional to the chase speed. Step
            // length stays fixed; actual velocity drives the faster cadence.
            const bool bRun=SmoothedSpeed>RunSpeed*(PresentedClip==TEXT("Run")?.54f:.68f);
            Key=bRun?TEXT("Run"):TEXT("Walk");
            TravelPhase=FMath::Fmod(TravelPhase+Speed*Delta/(bRun?272.f:180.f),1.f);
        }
        else if (FMath::Abs(MovingYaw)>17.f)
        {
            Key=MovingYaw>0.f?TEXT("PivotR"):TEXT("PivotL");
            TurnPhase=FMath::Fmod(TurnPhase+FMath::Abs(Turn)/48.f,1.f);
            Sample=TurnPhase*.9f;
        }
    }
    else if (Clock.Action==EChoirAction::Stun) bLoop=true;
    auto* Clip=Clips.FindRef(Key).Get();
    if (!Clip) return;
    const float Length=FMath::Max(.001f,Clip->GetPlayLength());
    if (Key==TEXT("Walk") || Key==TEXT("Run")) Sample=TravelPhase*Length;
    if (bLoop) Sample=FMath::Fmod(Sample,Length);
    if ((Clock.Action==EChoirAction::Hit || Clock.Action==EChoirAction::Stagger) && Clock.Duration>.001f)
        Sample=Length*FMath::Clamp(Age/Clock.Duration,0.f,1.f);
    if (PresentedSerial!=Clock.Serial || PresentedClip!=Key || Anim->ActiveClip!=Clip)
    {
        const bool bStrike=Clock.Action==EChoirAction::Bite || Choir::IsRake(Clock.Action);
        const float Blend=Clock.Action==EChoirAction::Hit?.045f:(bStrike?.075f:(bLoop?.16f:.11f));
        Anim->TransitionTo(Clip,bLoop,true,Blend);
        PresentedClip=Key;
        PresentedSerial=Clock.Serial;
    }
    // A proxy can first see an action after its entire blend, including a
    // finished death pose. Never freeze the old snapshot on that first tick.
    if (Clock.Action!=EChoirAction::Free) Anim->SetControlledBlendTime(Age);
    Anim->SetCombatTime(Sample);
}

void AAbyssalChoirMatriarch::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (HasAuthority() && !IsDead()) TickAuthority(float(Now()-Clock.Start),DeltaSeconds);
    const float Age=FMath::Max(0.f,float(Now()-Clock.Start));
    Present(Age,DeltaSeconds);
    if (Clock.Action==EChoirAction::Sonic && GetNetMode()!=NM_DedicatedServer) ShowCall(Age);
    if (Clock.Action==EChoirAction::WingVolley && GetNetMode()!=NM_DedicatedServer) ShowVolley(Age);
    if (IsDead() && bDeathStarted && !bCorpseStarted && GetNetMode()!=NM_DedicatedServer)
    {
        // Budget fallback only. The animation handles folding, while gravity
        // carries the mesh to a real support surface if the pawn died in air.
        auto* Body=GetMesh();
        const FVector Base=Body->GetComponentLocation();
        FallbackFallSpeed=FMath::Max(-4000.f,FallbackFallSpeed+GetWorld()->GetGravityZ()*DeltaSeconds);
        const double Drop=FallbackFallSpeed*DeltaSeconds;
        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ChoirFallbackFloor),true,this);
        FHitResult Floor;
        const bool bSupported=GetWorld()->LineTraceSingleByObjectType(Floor,Base+FVector(0,0,18),
            Base+FVector(0,0,Drop-2.),Objects,Query) && Floor.ImpactNormal.Z>.45f;
        Body->AddWorldOffset(FVector(0,0,bSupported?Floor.ImpactPoint.Z-Base.Z:Drop),false,nullptr,ETeleportType::TeleportPhysics);
        if (bSupported) FallbackFallSpeed=0.f;
        if (bSupported && Age>=Clock.Duration)
        {
            Corpse->FreezeAnimatedPose(Body);
            SetActorTickEnabled(false);
        }
    }
}

float AAbyssalChoirMatriarch::TakeDamage(float Amount,const FDamageEvent& Event,AController* InstigatorCtrl,AActor* Causer)
{
    if (!HasAuthority() || IsDead() || !CanBeDamaged() || Amount<=0.f) return 0.f;
    APawn* Attacker=InstigatorCtrl?InstigatorCtrl->GetPawn().Get():Cast<APawn>(Causer);
    if (Attacker && Attacker->FindComponentByClass<UMonsterCombatComponent>() && !Attacker->ActorHasTag(TEXT("Friendly"))) return 0.f;
    const float Damage=UDevelopmentTuningSubsystem::ShouldOneHitKill(this,InstigatorCtrl,Causer)?Health:
        CombatFormulaRuntime::MitigateMonster(this,Amount,Event.DamageTypeClass?Event.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr,Causer);
    const float Applied=FMath::Clamp(Damage,0.f,Health);
    if (Applied<=0.f) return 0.f;
    Health-=Applied;
    const bool bKilled=Health<=0.f;
    if (bKilled)
    {
        if (GetNetMode()!=NM_DedicatedServer) Corpse->PrepareDeath(GetMesh());
        FallbackFallSpeed=FMath::Min(0.f,float(GetVelocity().Z));
        Enter(EChoirAction::Death,96.f/60.f);
    }
    Super::TakeDamage(Applied,Event,InstigatorCtrl,Causer);
    if (bKilled)
    {
        SetCanBeDamaged(false);
        ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),InstigatorCtrl,this);
        ColdSteelSkills::AwardKillByOwner(GetGameInstance(),InstigatorCtrl,this,ExperienceReward);
        SetLifeSpan(CorpseSeconds);
    }
    else if (!IsDead())
    {
        Combat->ReceiveHit(Applied,Attacker,MonsterToughness::FormOf(Event.DamageTypeClass));
    }
    ForceNetUpdate();
    return Applied;
}

void AAbyssalChoirMatriarch::StartDeathPresentation()
{
    if (bDeathStarted) return;
    bDeathStarted=true;
    if (GetNetMode()==NM_DedicatedServer)
    {
        // The corpse has no gameplay collision. Replicate the death clock
        // and keep the actor's lifespan timer, without an XPBD simulation.
        GetMesh()->SetComponentTickEnabled(false);
        SetActorTickEnabled(false);
    }
    else
    {
        GetMesh()->bEnableUpdateRateOptimizations=false;
        GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        // A newly relevant corpse has no live pose to inherit. Sample the
        // authored fall at server age instead of dropping a fresh bind pose.
        const bool bHavePose=HasAuthority() || (!PresentedClip.IsNone() && GetMesh()->WasRecentlyRendered(.3f) &&
            Now()-Clock.Start<Clock.Duration);
        if (bHavePose)
        {
            if (!HasAuthority()) Corpse->PrepareDeath(GetMesh());
            Corpse->Rig = EMonsterCorpseRig::Humanoid;
            Corpse->bAllowClientPresentation = true;
            bCorpseStarted = Corpse->Start(GetMesh(), FVector::ZeroVector, true);
        }
    }
    GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (!bCorpseStarted)
    {
        GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    if (auto* AI=Cast<AMonsterAIController>(GetController())) AI->SetDecisionEnabled(false);
}

bool AAbyssalChoirMatriarch::BuildChoirPhysics(USkeletalMesh* MeshAsset)
{
#if WITH_EDITOR
    if (!MeshAsset || !MeshAsset->GetPhysicsAsset()) return false;
    auto* Asset=MeshAsset->GetPhysicsAsset();
    const auto& Ref=MeshAsset->GetRefSkeleton();
    TArray<FTransform> Frames=Ref.GetRefBonePose();
    for (int32 I=0; I<Frames.Num(); ++I)
        if (Ref.GetParentIndex(I)!=INDEX_NONE) Frames[I]*=Frames[Ref.GetParentIndex(I)];
    struct FPart { const TCHAR* From; const TCHAR* To; float Radius; };
    const FPart Parts[] = {
        {TEXT("Pelvis"),TEXT("Spine01"),67},{TEXT("Spine01"),TEXT("Spine02"),84},
        {TEXT("Spine02"),TEXT("Chest"),94},{TEXT("Chest"),TEXT("Neck01"),88},
        {TEXT("Neck01"),TEXT("Head"),61},{TEXT("Head"),TEXT("Jaw"),55},{TEXT("Jaw"),nullptr,43},
        {TEXT("Ear1_L"),TEXT("Ear3_L"),22},{TEXT("Ear1_R"),TEXT("Ear3_R"),22},
        {TEXT("Shoulder_L"),TEXT("Elbow_L"),46},{TEXT("Shoulder_R"),TEXT("Elbow_R"),46},
        {TEXT("Elbow_L"),TEXT("Forewing_L"),38},{TEXT("Elbow_R"),TEXT("Forewing_R"),38},
        {TEXT("Forewing_L"),TEXT("Wrist_L"),29},{TEXT("Forewing_R"),TEXT("Wrist_R"),29},
        {TEXT("Wrist_L"),TEXT("WingClaw2_3_L"),28},{TEXT("Wrist_R"),TEXT("WingClaw2_3_R"),28},
        {TEXT("Hip_L"),TEXT("Knee_L"),43},{TEXT("Hip_R"),TEXT("Knee_R"),43},
        {TEXT("Knee_L"),TEXT("Hock_L"),34},{TEXT("Knee_R"),TEXT("Hock_R"),34},
        {TEXT("Hock_L"),TEXT("Foot_L"),24},{TEXT("Hock_R"),TEXT("Foot_R"),24},
        {TEXT("Foot_L"),TEXT("Toe1_2_L"),23},{TEXT("Foot_R"),TEXT("Toe1_2_R"),23}
    };
    for (const FPart& Part : Parts)
        if (Ref.FindBoneIndex(Part.From)==INDEX_NONE || (Part.To && Ref.FindBoneIndex(Part.To)==INDEX_NONE)) return false;
    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();
    for (const FPart& Part : Parts)
    {
        auto* Body=NewObject<USkeletalBodySetup>(Asset,NAME_None,RF_Transactional);
        Body->BoneName=Part.From;
        Body->CollisionTraceFlag=CTF_UseSimpleAsComplex;
        Body->PhysicsType=PhysType_Default;
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility,ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn,ECR_Ignore);
        Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        const auto& Frame=Frames[Ref.FindBoneIndex(Part.From)];
        const float Scale=FMath::Max(.01f,float(Frame.GetScale3D().GetAbsMax()));
        if (Part.To)
        {
            const FVector End=Frame.InverseTransformPosition(Frames[Ref.FindBoneIndex(Part.To)].GetLocation());
            FKSphylElem Capsule;
            Capsule.Center=End*.5;
            Capsule.Rotation=FRotationMatrix::MakeFromZ(End).Rotator();
            Capsule.Radius=Part.Radius/Scale;
            Capsule.Length=FMath::Max(1.f,float(End.Size())-Capsule.Radius*.48f);
            Body->AggGeom.SphylElems.Add(Capsule);
        }
        else
        {
            FKSphereElem Sphere;
            Sphere.Radius=Part.Radius/Scale;
            Body->AggGeom.SphereElems.Add(Sphere);
        }
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    }
    Asset->UpdateBodySetupIndexMap();
    for (int32 I=0;I<Asset->SkeletalBodySetups.Num();++I)
    {
        const auto Name=Asset->SkeletalBodySetups[I]->BoneName;
        const int32 Bone=Ref.FindBoneIndex(Name);
        int32 Parent=Ref.GetParentIndex(Bone);
        while (Parent!=INDEX_NONE && Asset->FindBodyIndex(Ref.GetBoneName(Parent))==INDEX_NONE) Parent=Ref.GetParentIndex(Parent);
        if (Parent==INDEX_NONE) continue;
        auto* Joint=NewObject<UPhysicsConstraintTemplate>(Asset,NAME_None,RF_Transactional);
        auto& C=Joint->DefaultInstance;
        C.JointName=Name;
        C.ConstraintBone1=Name;
        C.ConstraintBone2=Ref.GetBoneName(Parent);
        const FTransform Anchor(Frames[Bone].GetRotation(),Frames[Bone].GetLocation());
        C.SetRefFrame(EConstraintFrame::Frame1,Anchor.GetRelativeTransform(Frames[Bone]));
        C.SetRefFrame(EConstraintFrame::Frame2,Anchor.GetRelativeTransform(Frames[Parent]));
        C.SetLinearXLimit(LCM_Locked,0);
        C.SetLinearYLimit(LCM_Locked,0);
        C.SetLinearZLimit(LCM_Locked,0);
        C.SetAngularSwing1Limit(ACM_Limited,I<7?25.f:50.f);
        C.SetAngularSwing2Limit(ACM_Limited,I<7?18.f:30.f);
        C.SetAngularTwistLimit(ACM_Limited,16.f);
        C.SetDisableCollision(true);
        Joint->SetDefaultProfile(C);
        Asset->ConstraintSetup.Add(Joint);
        for (int32 J=0;J<I;++J) Asset->DisableCollision(I,J);
    }
    Asset->UpdateBoundsBodiesArray();
    Asset->MarkPackageDirty();
    MeshAsset->SetEnablePerPolyCollision(false);
    MeshAsset->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
