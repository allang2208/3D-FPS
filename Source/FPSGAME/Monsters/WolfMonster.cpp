#include "WolfMonster.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterTargeting.h"
#include "HillsWildlifeAudio.h"
#include "WildlifeDistanceActivity.h"
#include "WildlifeSubsystem.h"
#include "WildlifeAnimal.h"
#include "GameFramework/GameStateBase.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "Net/UnrealNetwork.h"
#include "ZombieDogAppearanceComponent.h"
#include "QuadrupedAnimationTemplate.h"
#include "MonsterCombatComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "MonsterCombatTuning.h"
#include "MonsterMeleeSpacing.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterIdleBreathingMeshComponent.h"
#include "FPSCombatHealthComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/PackagePath.h"
#include "UObject/Package.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/ConstructorHelpers.h"

AWolfMonster::AWolfMonster(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterIdleBreathingMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    WildlifeAudio = CreateDefaultSubobject<UHillsWildlifeAudio>(TEXT("HillsWildlifeAudio"));
    DistanceActivity = CreateDefaultSubobject<UWildlifeDistanceActivity>(TEXT("WildlifeDistanceActivity"));
    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    WoundAppearance = CreateDefaultSubobject<UZombieDogAppearanceComponent>(TEXT("WoundAppearance"));
    CorpseRagdoll = CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("CorpseRagdoll"));
    CorpseRagdoll->Rig = EMonsterCorpseRig::Canine;
    CorpseRagdoll->bAllowClientPresentation = true;
    Combat->StaggerDuration = .45f;
    DeathAnimationFraction = MonsterCombatTuning::DeathAnimationFraction;
    GetCapsuleComponent()->InitCapsuleSize(34.f, 60.f);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    GetMesh()->SetCollisionObjectType(ECC_Pawn);
    GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
    GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    GetMesh()->SetAnimInstanceClass(UQuadrupedTemplateAnimInstance::StaticClass());
    bUseControllerRotationYaw = false;
    BaseEyeHeight = 15.f;
    auto* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = true;
    Move->RotationRate = FRotator(0, 360, 0);
    Move->MaxWalkSpeed = ChaseSpeed;
    Move->MaxAcceleration = 1400.f;
    Move->BrakingDecelerationWalking = 1600.f;
    Move->bRunPhysicsWithNoController = true;
    Move->MaxStepHeight = 40.f;
    Move->bCanWalkOffLedges = false;
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    static ConstructorHelpers::FClassFinder<AMonsterAIController> AI(TEXT("/Game/Monsters/AI/BP_MonsterAIController"));
    AIControllerClass = AI.Succeeded() ? AI.Class.Get() : AMonsterAIController::StaticClass();
    Tags.Add(TEXT("Enemy")); Tags.Add(TEXT("Wolf"));
    // Pack pursuit: stronger bend and a wider lane spread than the shambling zombies.
    ArcPathing.ArcStrength = .75f;
    ArcPathing.ArcMidPoints = 4;
    ArcPathing.LaneOffset = 170.f;
}

void AWolfMonster::GetMoveToParameters_Implementation(float& ArcStrength, int32& NumMidPoints,
    EAPSArcMidpointMode& MidpointMode, float& LaneOffset) const
{
    MonsterArcPathing::FillMoveParameters(this, ArcPathing, ArcStrength, NumMidPoints, MidpointMode, LaneOffset);
}

void AWolfMonster::FindCustomPath_Implementation(FVector const& StartLocation, FVector const& EndLocation,
    TArray<FVector>& OutPath, float ArcStrength, UWorld* World, bool& bUseCustomPath, bool& bFound) const
{
    MonsterArcPathing::IgnoreCustomPath(StartLocation, EndLocation, OutPath, ArcStrength, World, bUseCustomPath, bFound);
}

void AWolfMonster::AlignVisual()
{
    if (!AnimationSet || !AnimationSet->ReferenceMesh) return;
    USkeletalMesh* Visual = AnimationSet->ReferenceMesh;
    GetMesh()->SetSkeletalMeshAsset(Visual);
    // The source wolf faces component +Y; UE Character movement faces +X.
    GetMesh()->SetRelativeRotation(FRotator(0, -90.f, 0));
    const auto Bounds = Visual->GetBounds();
    GetMesh()->SetRelativeLocation(FVector(0, 0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - (Bounds.Origin.Z - Bounds.BoxExtent.Z)));
}
void AWolfMonster::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform); AlignVisual();
    WoundAppearance->ApplyAppearance(GetMesh());
}
UQuadrupedTemplateAnimInstance* AWolfMonster::Animation() const { return Cast<UQuadrupedTemplateAnimInstance>(GetMesh()->GetAnimInstance()); }
float AWolfMonster::ClipLength(FName Action) const
{
    UAnimSequence* Clip = AnimationSet ? AnimationSet->FindSequence(Action) : nullptr;
    return Clip ? Clip->GetPlayLength() : 0.f;
}
void AWolfMonster::PostInitializeComponents()
{
    bWildlifeWolf = UWildlifeSubsystem::IsWildlifeMap(GetWorld()) && UWildlifeSubsystem::IsCatalogClass(FSoftObjectPath(GetClass()));
    CorpseRagdoll->bAllowClientPresentation = bWildlifeWolf;
    Super::PostInitializeComponents();
    UWorld* World = GetWorld();
    if (!World->IsGameWorld() || !HasAuthority() || UWildlifeSubsystem::IsWildlifeMap(World)) return;

    // Synthetic combat fixtures construct the native wolf in an unsaved, standalone world.
    const bool bNativeMapWolf = GetClass() == StaticClass()
        && (World->WorldType == EWorldType::PIE || !World->GetPackage()->GetLoadedPath().IsEmpty());
    // The zombie dog inherits the wolf blueprint and has its own combat spawning rules.
    if (bNativeMapWolf || UWildlifeSubsystem::IsCatalogClass(FSoftObjectPath(GetClass())))
        Destroy();
}

void AWolfMonster::BeginPlay()
{
    Super::BeginPlay();
    if (bWildlifeWolf) WildlifeAudio->SetSpecies(TEXT("wolf"));
    Home = GetActorLocation(); if(HasAuthority()){MaxHealth*=static_cast<float>(MonsterCoreStats::HealthMultiplier()); Health = FMath::Max(1.f, MaxHealth);} // 全局生命成长层；归巢回血读取的也是放大后的 MaxHealth
    AlignVisual();
    WoundAppearance->ApplyAppearance(GetMesh());
    if (!Animation() || !Animation()->SetAnimationSet(AnimationSet))
    {
        UE_LOG(LogTemp, Error, TEXT("WOLF_ANIMATION_SET_MISSING %s"), *GetName());
        SetActorTickEnabled(false); return;
    }
    Animation()->bUseOwnerVelocity = true;
    // Character state and contact sampling precede presentation's ordinary tick.
    GetMesh()->AddTickPrerequisiteActor(this);
    GetMesh()->AddTickPrerequisiteComponent(Combat);
    EnterState(HasAuthority()?EWolfState::Idle:State);
    if (!HasAuthority() && bWildlifeWolf && WildlifeHitPresentation.Revision) StartHitPresentation();
    if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
}
bool AWolfMonster::Busy() const
{
    return Dead() || State == EWolfState::Howl || State == EWolfState::Bite || State == EWolfState::Pounce || State == EWolfState::Stagger || State == EWolfState::Recovery || State == EWolfState::Flee;
}
FVector AWolfMonster::Mouth() const
{
    const bool bDedicated = IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer;
    if (!bDedicated && GetMesh() && GetMesh()->GetNumComponentSpaceTransforms() > 0)
    {
        if (GetMesh()->DoesSocketExist(TEXT("head")))
            return GetMesh()->GetSocketLocation(TEXT("head")) + GetActorForwardVector() * 18.f;
        if (GetMesh()->DoesSocketExist(TEXT("Wolf_-Head")))
            return GetMesh()->GetSocketLocation(TEXT("Wolf_-Head")) + GetActorForwardVector() * 18.f;
    }
    return GetActorLocation() + GetActorForwardVector() * 58.f + FVector(0.f, 0.f, 22.f);
}
bool AWolfMonster::CanSee(const AActor* Actor) const
{
    if (!IsValid(Actor)) return false;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(WolfSight), false, this);
    Query.AddIgnoredActor(Actor);
    const auto* Body=MonsterTargeting::ContactBody(Cast<APawn>(Actor));
    Query.AddIgnoredActor(Body);
    return !GetWorld()->LineTraceSingleByChannel(Hit, Mouth(), Body?Body->GetActorLocation():Actor->GetActorLocation(), ECC_Visibility, Query);
}
bool AWolfMonster::CanAttack(APawn* Victim) const
{
    if (!IsValid(Victim) || Busy() || !HasAttackSupport()) return false;
    const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
    if (Vitals && Vitals->IsDead()) return false;
    if(IceWallCombat::BlockingWall(this,Victim,BiteTriggerRange))
    {
        const auto* Bite=AnimationSet?AnimationSet->FindAction(TEXT("AttackBite")):nullptr;
        return BiteCooldownLeft<=0.f&&Bite&&Bite->ContactStartSeconds>=0.f&&Bite->ContactEndSeconds>Bite->ContactStartSeconds;
    }
    const FVector Offset = MonsterTargeting::ContactBody(Victim)->GetActorLocation() - GetActorLocation();
    if (bUsePredictiveHunting ? !HuntingSightFrom(Victim, GetActorLocation()) : (FMath::Abs(Offset.Z) > 120.f || !CanSee(Victim))) return false;
    const float Distance = Offset.Size2D();
    if (bHowlOnEncounter && !bHasAlerted && Distance > PounceMinRange && Distance <= AggroRadius && ClipLength(TEXT("Howl")) > 0.f) return true;
    const auto* Bite = AnimationSet ? AnimationSet->FindAction(TEXT("AttackBite")) : nullptr;
    const auto* Pounce = AnimationSet ? AnimationSet->FindAction(TEXT("AttackPounce")) : nullptr;
    if (bUsePredictiveHunting)
    {
        if (CanBiteFrom(Victim, GetActorLocation(), BiteTriggerRange))
            return BiteCooldownLeft <= 0.f && Bite && Bite->ContactStartSeconds >= 0.f && Bite->ContactEndSeconds > Bite->ContactStartSeconds;
        FVector Landing;
        return PounceCooldownLeft <= 0.f && Pounce && Pounce->ContactStartSeconds >= 0.f &&
            Pounce->ContactEndSeconds > Pounce->ContactStartSeconds && BuildHuntingPounce(Victim, Landing);
    }
    return (Distance <= BiteTriggerRange && BiteCooldownLeft <= 0.f && Bite && Bite->ContactStartSeconds >= 0.f && Bite->ContactEndSeconds > Bite->ContactStartSeconds)
        || (Distance >= PounceMinRange && Distance <= PounceMaxRange && PounceCooldownLeft <= 0.f && Pounce && Pounce->ContactStartSeconds >= 0.f && Pounce->ContactEndSeconds > Pounce->ContactStartSeconds);
}
bool AWolfMonster::StartAttack(APawn* Victim)
{
    if (!HasAuthority() || !CanAttack(Victim)) return false;
    Target = Victim;
    AttackDirection = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
    const float Distance = FVector::Dist2D(Victim->GetActorLocation(), GetActorLocation());
    const bool AttackWall=IceWallCombat::BlockingWall(this,Victim,BiteTriggerRange)!=nullptr;
    if (!AttackWall && bHowlOnEncounter && !bHasAlerted && Distance > PounceMinRange && ClipLength(TEXT("Howl")) > 0.f)
    {
        bHasAlerted = true; bPackAlertSent = false;
        EnterState(EWolfState::Howl);
    }
    else if (AttackWall || (bUsePredictiveHunting ? CanBiteFrom(Victim, GetActorLocation(), BiteTriggerRange) : Distance <= BiteTriggerRange))
    {
        if (BiteWindup > SMALL_NUMBER || !bUsePredictiveHunting) FaceAttackDirection(AttackDirection);
        bHasAlerted = true; BiteCooldownLeft = BiteCooldown;
        OnPrepareMeleeAttack(Victim, Distance);
        EnterState(EWolfState::Bite);
    }
    else
    {
        if (PounceWindup > SMALL_NUMBER || !bUsePredictiveHunting) FaceAttackDirection(AttackDirection);
        bHasAlerted = true; PounceCooldownLeft = PounceCooldown;
        PounceOrigin = GetActorLocation();
        PounceHeightDelta = 0.f;
        // Lock the landing direction/length now. A sidestep can evade the pounce.
        // Legacy bites still test the physical mouth against the target
        // capsule. Respect the shorter mouth probe on the dedicated server.
        float TargetR=0.f,TargetHH=0.f;
        MonsterTargeting::ContactBody(Victim)->GetSimpleCollisionCylinder(TargetR,TargetHH);
        const float Stop=FMath::Max(110.f,FMath::Min(MonsterMeleeSpacing::CanineFront+TargetR+2.f,
            58.f+TargetR+ContactRadius-4.f));
        PounceDistance = FMath::Clamp(Distance - Stop, 0.f, FMath::Max(0.f,PounceMaxRange - Stop));
        LastPounceSourceTime = 0.f; ActivePounceFlightSeconds = 0.f; bPounceBlocked = false;
        EnterState(EWolfState::Pounce);
    }
    if (auto* AI = Cast<AMonsterAIController>(GetController())) { AI->StopMovement(); AI->UpdateKnowledge(); }
    return true;
}
void AWolfMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(AWolfMonster,NetworkStateStarted);
    DOREPLIFETIME(AWolfMonster,Health);DOREPLIFETIME(AWolfMonster,MaxHealth);
    DOREPLIFETIME(AWolfMonster, State);DOREPLIFETIME(AWolfMonster,ActivePounceFlightSeconds);
    DOREPLIFETIME(AWolfMonster, SoftDeathLeadSeconds);
    DOREPLIFETIME(AWolfMonster, WildlifeHitPresentation);
}
void AWolfMonster::OnRep_State()
{
    if (Dead()) DistanceActivity->LeaveForDeath();
    // 远端副本：EnterState 本身是表现内聚的（动画/移动标志），直接重放。
    if(!HasAuthority())EnterState(State);
}
void AWolfMonster::EnterState(EWolfState NewState)
{
    if(HasAuthority())
    {
        const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
        NetworkStateStarted = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);
    }
    State = NewState; StateSeconds = 0.f;
    if (Dead() && bWildlifeWolf)
    {
        DistanceActivity->LeaveForDeath();
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        GetMesh()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    }
    if (Dead())
    {
        if (auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
            ContactSub->UnregisterEntity(this);
        OnDeathPresentationStarted();
    }
    if (Dead() && UsesCustomSchemeCDeath()) return;
    // Remote clients play the exact same Powered Ragdoll V3 (or boneless soft-body for InfectedDog/BellowSac)
    // when State transitions to Ragdoll!
    if (!HasAuthority() && State == EWolfState::Ragdoll)
    {
        if (!CorpseRagdoll->WasAttempted() && !CorpseRagdoll->IsFrozen())
        {
            const bool bSoft = CorpseRagdoll->ShouldUseSoftBodyDeath(GetMesh());
            const float LeadAt = bSoft
                ? (SoftDeathLeadSeconds > 0.f ? SoftDeathLeadSeconds : ClipLength(TEXT("Death")) * DeathAnimationFraction)
                : FMath::Min(0.12f, ClipLength(TEXT("Death")) * (bUseRagdoll ? DeathAnimationFraction : 1.f));
            SampleAction(TEXT("Death"), LeadAt);
            if (!bUseRagdoll || !CorpseRagdoll->Start(GetMesh(), IncomingHitDirection.GetSafeNormal2D() * 115.f))
                CorpseRagdoll->FreezeAnimatedPose(GetMesh());
        }
        return;
    }
    if (State == EWolfState::Dying && SoftDeathLeadSeconds <= 0.f && CorpseRagdoll->TryStartSoftDeath(GetMesh())) return;
    const bool Moving = State == EWolfState::Chase || State == EWolfState::Returning || State == EWolfState::Flee;
    const bool bSmoothStop = ShouldBrakeSmoothlyToIdle() && (State == EWolfState::Idle || State == EWolfState::Recovery);
    GetCharacterMovement()->bOrientRotationToMovement = Moving;
    GetCharacterMovement()->MaxWalkSpeed = State == EWolfState::Returning ? WalkSpeed : ChaseSpeed;
    if (!Moving && !bSmoothStop) GetCharacterMovement()->StopMovementImmediately();
    if (auto* Anim = Animation())
    {
        if (State == EWolfState::Bite || State == EWolfState::Pounce)
        {
            bAttackConsumed = false; bAttackAnimationStarted = false;
            const float Windup = State == EWolfState::Pounce ? PounceWindup : BiteWindup;
            if (Windup <= SMALL_NUMBER)
            {
                bAttackAnimationStarted = true;
                const FName Action = State == EWolfState::Pounce ? TEXT("AttackPounce") : ResolveMeleeActionName();
                Anim->PlayTemplateAction(Action, true);
            }
            else
            {
                Anim->PlayTemplateAction(TEXT("IdleAlert"), false);
            }
        }
        else if (State == EWolfState::Howl) Anim->PlayTemplateAction(TEXT("Howl"), true);
        else if (State == EWolfState::Dying) Anim->PlayTemplateAction(TEXT("Death"), true);
        else if (State != EWolfState::Stagger && State != EWolfState::Ragdoll) Anim->ResumeLocomotion(ShouldBrakeSmoothlyToIdle() ? .22f : .18f);
    }
}
void AWolfMonster::SetLocomotion(bool bMoving, bool bReturning)
{
    if (Busy()) return;
    const EWolfState Next = bMoving ? (bReturning ? EWolfState::Returning : EWolfState::Chase) : EWolfState::Idle;
    if (State != Next) EnterState(Next);
}
void AWolfMonster::ReachedHome()
{
    Health = MaxHealth; bHasAlerted = false; Target.Reset();
    SetLocomotion(false, false);
}
void AWolfMonster::SampleAction(FName Action, float SourceSeconds)
{
    if (auto* Anim = Animation())
    {
        if (Anim->ActiveAction != Action) Anim->PlayTemplateAction(Action, true);
        Anim->SetActionTime(SourceSeconds);
        Anim->SyncPoseTransition(SourceSeconds);
        // Evaluate the source contact pose before querying its mouth position.
        GetMesh()->TickAnimation(0.f, false);
        GetMesh()->RefreshBoneTransforms();
    }
}
void AWolfMonster::TryContact(float SourceSeconds)
{
    if (bAttackConsumed || !Target.IsValid() || MonsterTargeting::IsDownedArtisan(Target.Get())) return;
    if(IceWallCombat::ApplyMelee(this,Target.Get(),BiteTriggerRange+35.f,State==EWolfState::Pounce?PounceDamage:BiteDamage))
    {bAttackConsumed=true;return;}
    const auto* Vitals = Target->FindComponentByClass<UFPSCombatHealthComponent>();
    if (Vitals && Vitals->IsDead()) return;
    if (bUsePredictiveHunting)
    {
        if (!HuntingContact(Target.Get(), State == EWolfState::Pounce)) return;
    }
    else
    {
        if (!CanSee(Target.Get())) return;
        const FVector Offset = Target->GetActorLocation() - GetActorLocation();
        if (Offset.Size2D() > BiteTriggerRange + 35.f || FVector::DotProduct(AttackDirection, Offset.GetSafeNormal2D()) < .35f) return;
        auto* TargetBody = Cast<UPrimitiveComponent>(MonsterTargeting::ContactBody(Target.Get())->GetRootComponent());
        FVector Closest;
        if (!TargetBody || TargetBody->GetClosestPointOnCollision(Mouth(), Closest) < 0.f || FVector::DistSquared(Mouth(), Closest) > FMath::Square(ContactRadius)) return;
    }
    // Consume before the callback: parry can synchronously cancel this attack.
    bAttackConsumed = true;
    const float HealthBefore = Vitals ? Vitals->Health : 0.f;
    const float Damage = State == EWolfState::Pounce ? PounceDamage : BiteDamage * FMath::Max(0.1f, ActiveMeleeDamageScale());
    const float Applied = UGameplayStatics::ApplyDamage(Target.Get(), Damage, GetController(), this, UEnemyMeleeDamage::StaticClass());
    if (Applied > 0.f)
    {
        ++SuccessfulHits;
        if (Target.IsValid() && (!Vitals || Vitals->Health < HealthBefore)) OnAttackLanded(Target.Get());
    }
}
float AWolfMonster::PounceFlightDuration(const FVector&, const FVector&) const
{
    return FMath::Max(.01f, PounceTravelEnd - PounceTravelStart);
}
void AWolfMonster::AdvancePounce(float SourceSeconds)
{
    if (bPounceBlocked || LastPounceSourceTime >= PounceTravelEnd || SourceSeconds < PounceTravelStart || PounceTravelEnd <= PounceTravelStart) return;
    auto* Move = GetCharacterMovement();
    if (!bPounceMovement)
    {
        if (bUsePredictiveHunting)
        {
            FVector Landing;
            // Replan at actual takeoff. Windup has already elapsed, so only the
            // remaining flight time is predicted; the airborne course then locks.
            if (!BuildHuntingPounce(Target.Get(), Landing))
            {
                bAttackConsumed = true; bPounceBlocked = true;
                PounceCooldownLeft = FMath::Min(PounceCooldownLeft, .75f);
                RecoverySeconds = .2f;
                EnterState(EWolfState::Recovery);
                return;
            }
            PounceOrigin = GetActorLocation();
            AttackDirection = (Landing-PounceOrigin).GetSafeNormal2D();
            PounceDistance = FVector::Dist2D(PounceOrigin, Landing);
            PounceHeightDelta = Landing.Z-PounceOrigin.Z;
            FaceAttackDirection(AttackDirection);
        }
        const FVector EndPoint = PounceOrigin + AttackDirection * PounceDistance + FVector(0, 0, PounceHeightDelta);
        ActivePounceFlightSeconds = FMath::Max(.01f, PounceFlightDuration(PounceOrigin, EndPoint));
        bPounceMovement = true;
        OnPounceFlightStarted();
        Move->SetMovementMode(MOVE_Flying);
        Move->StopMovementImmediately();
    }
    const float End = FMath::Min(SourceSeconds, PounceTravelEnd);
    float Time = FMath::Max(LastPounceSourceTime, PounceTravelStart);
    while (Time < End - SMALL_NUMBER)
    {
        const float PrevStep = Time;
        Time = FMath::Min(End, Time + 1.f / 60.f);
        const float Alpha = (Time - PounceTravelStart) / (PounceTravelEnd - PounceTravelStart);
        FVector EndPoint = PounceOrigin + AttackDirection * PounceDistance + FVector(0, 0, PounceHeightDelta);
        const FVector DirBefore = AttackDirection;
        AdjustPounceAirSteering(PounceOrigin, Alpha, Time - PrevStep, AttackDirection, EndPoint);
        if (!AttackDirection.Equals(DirBefore, 1e-4f))
        {
            PounceDistance = FVector::Dist2D(PounceOrigin, EndPoint);
            PounceHeightDelta = EndPoint.Z - PounceOrigin.Z;
            FaceAttackDirection(AttackDirection);
        }
        const FVector Desired = PouncePathPoint(PounceOrigin, EndPoint, Alpha);
        FVector FlightDelta=Desired-GetActorLocation();
        bool Limited=false;
        const float Horizontal=float(FlightDelta.Size2D());
        if(Horizontal>.01f)
        {
            if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            {
                // The lane may have been clear at takeoff but crossed since.
                // Stop on this substep. Never pay the rejected travel later.
                const float Skin=bUsePredictiveHunting?MonsterMeleeSpacing::AirSkin:2.f;
                const float Safe=Contacts->ClampMonsterStepToPlayers(this,FlightDelta,Horizontal,Skin,nullptr,true);
                if(Safe<Horizontal-.01f)
                {
                    FlightDelta*=Safe/Horizontal;
                    Limited=true;
                }
            }
        }
        FHitResult Hit;
        Move->SafeMoveUpdatedComponent(FlightDelta, GetActorQuat(), true, Hit);
        if (Hit.bBlockingHit)
        {
            bPounceBlocked = true;
            const bool bLandingTouchdown = Alpha >= 0.78f && Move->IsWalkable(Hit);
            if (Hit.GetActor() != Target.Get() && !bLandingTouchdown) bAttackConsumed = true;
            break;
        }
        if (Limited) { bPounceBlocked = true; break; }
    }
    LastPounceSourceTime = End;
    if (bPounceBlocked || SourceSeconds >= PounceTravelEnd) FinishPounceMovement();
}
void AWolfMonster::FinishPounceMovement()
{
    if (!bPounceMovement) return;
    bPounceMovement = false;
    GetCharacterMovement()->StopMovementImmediately();
    GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    GetCharacterMovement()->bForceNextFloorCheck = true;
}
void AWolfMonster::AdvanceAttack(float PreviousSeconds)
{
    const EWolfState AttackState = State;
    const FName Action = State == EWolfState::Pounce ? TEXT("AttackPounce") : ResolveMeleeActionName();
    const float Windup = State == EWolfState::Pounce ? PounceWindup : BiteWindup;
    const float ElapsedNow = FMath::Max(0.f, StateSeconds - Windup);
    const float ElapsedBefore = FMath::Max(0.f, PreviousSeconds - Windup);
    // The pre-bite crouch is part of the same approach. Starting the clock
    // at animation playback loses the first 120 ms against a retreating pawn.
    if (!bUsePredictiveHunting && AttackState==EWolfState::Bite && AnimationSet && Target.IsValid())
    {
        const auto* BiteDef=AnimationSet->FindAction(Action);
        if (BiteDef && BiteDef->ContactStartSeconds>=0.f && PreviousSeconds<Windup+BiteDef->ContactStartSeconds && CanSee(Target.Get()))
        {
            const float Stand=58.f+Target->GetSimpleCollisionRadius()+ContactRadius-6.f;
            MonsterMeleeSpacing::WindupStep(this,Target.Get(),PreviousSeconds,StateSeconds,
                Windup+BiteDef->ContactStartSeconds,Stand,76.f,0.f,2.f);
        }
    }
    if (bUsePredictiveHunting) TrackHuntingWindup(PreviousSeconds);
    if (StateSeconds < Windup) return;
    if (!bAttackAnimationStarted)
    {
        bAttackAnimationStarted = true;
        if (auto* Anim = Animation()) Anim->PlayTemplateAction(Action, true);
    }
    if (State == EWolfState::Pounce && ActivePounceFlightSeconds <= 0.f && !bPounceBlocked && ElapsedBefore < PounceTravelStart)
    {
        AdvancePounceWindup(ElapsedBefore, FMath::Min(ElapsedNow, PounceTravelStart));
        if (State != AttackState) return;
    }
    // Lock duration against the actual takeoff plan before mapping this frame.
    // Movement, contact sampling and animation still consume one source clock.
    if (State == EWolfState::Pounce && ActivePounceFlightSeconds <= 0.f &&
        !bPounceBlocked && ElapsedNow >= PounceTravelStart)
    {
        AdvancePounce(PounceTravelStart);
        if (State != AttackState) return;
    }
    auto SourceTime = [&](float Elapsed)
    {
        if (State != EWolfState::Pounce || ActivePounceFlightSeconds <= 0.f || Elapsed <= PounceTravelStart) return Elapsed;
        const float Flight = Elapsed - PounceTravelStart;
        if (Flight < ActivePounceFlightSeconds)
            return PounceTravelStart + Flight / ActivePounceFlightSeconds * (PounceTravelEnd - PounceTravelStart);
        return PounceTravelEnd + Flight - ActivePounceFlightSeconds;
    };
    const float Now = SourceTime(ElapsedNow), Before = SourceTime(ElapsedBefore);
    const float CommitLockTime = State == EWolfState::Pounce ? PounceTravelStart
        : (AnimationSet && AnimationSet->FindAction(Action) ? AnimationSet->FindAction(Action)->ContactStartSeconds : 0.f);
    const bool bSmoothReAim = ShouldAllowComboReAimTracking(Now);
    if (bSmoothReAim && Target.IsValid())
    {
        const FVector ToLive = (MonsterTargeting::ContactBody(Target.Get())->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
        if (!ToLive.IsNearlyZero())
        {
            FaceAttackDirection(ToLive, FMath::Max(0.f, ElapsedNow - ElapsedBefore));
            AttackDirection = GetActorForwardVector().GetSafeNormal2D();
        }
    }
    else if (Windup > SMALL_NUMBER || !bUsePredictiveHunting || ElapsedNow >= CommitLockTime)
    {
        FaceAttackDirection(AttackDirection);
    }
    if (State == EWolfState::Bite && ShouldResetComboContact(Before, Now))
    {
        bAttackConsumed = false;
        if (!bSmoothReAim && Target.IsValid())
        {
            const FVector ToLive = (MonsterTargeting::ContactBody(Target.Get())->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
            if (!ToLive.IsNearlyZero())
            {
                const float CurYaw = AttackDirection.Rotation().Yaw;
                const float LiveYaw = ToLive.Rotation().Yaw;
                const float ReAimYaw = CurYaw + FMath::Clamp(FMath::FindDeltaAngleDegrees(CurYaw, LiveYaw), -55.f, 55.f);
                AttackDirection = FRotator(0.f, ReAimYaw, 0.f).Vector().GetSafeNormal2D();
                FaceAttackDirection(AttackDirection);
            }
        }
    }
    const auto* Definition = AnimationSet->FindAction(Action);
    if (bUsePredictiveHunting && AttackState == EWolfState::Bite && Definition && Target.IsValid() && CanSee(Target.Get()))
        MonsterMeleeSpacing::Beat(this, Target.Get(), Before, Now, Definition->ContactStartSeconds, MonsterMeleeSpacing::EStep::Assist);
    const bool InContact = Definition && Definition->ContactStartSeconds >= 0.f
        && Before < Definition->ContactEndSeconds && Now >= Definition->ContactStartSeconds;
    // If a long frame crosses the complete window, consume the contact pose before
    // advancing to the recovery pose. Both movement and animation use source time.
    if (InContact && !bAttackConsumed)
    {
        const float End = FMath::Clamp(Now, Definition->ContactStartSeconds, Definition->ContactEndSeconds - .0001f);
        const float Start = bUsePredictiveHunting ? FMath::Clamp(Before, Definition->ContactStartSeconds, End) : End;
        // A fast pounce can traverse the entire target during one long frame.
        // Sample the authored contact interval along the swept movement, with
        // bounded work and the existing once-per-action damage consumption.
        const int32 Steps = FMath::Clamp(FMath::CeilToInt((End-Start)*60.f), 1, 16);
        for (int32 Step = 0; Step <= Steps; ++Step)
        {
            const float Contact = FMath::Lerp(Start, End, Step/static_cast<float>(Steps));
            if (State == EWolfState::Bite && !IsMeleeContactTimeAllowed(Contact)) continue;
            if (State == EWolfState::Pounce) AdvancePounce(Contact);
            if (State != AttackState) return;
            SampleAction(Action, Contact);
            TryContact(Contact);
            if (State != AttackState) return;
            if (bAttackConsumed || Start == End) break;
        }
    }
    if (State == EWolfState::Pounce)
    {
        AdvancePounce(Now);
        if (State == AttackState && !bPounceMovement && Now > PounceTravelEnd)
        {
            AdvancePounceLandingSkid(FMath::Max(Before, PounceTravelEnd), Now);
        }
    }
    else if (State == EWolfState::Bite) AdvanceMeleeLunge(Before, Now);
    if (State != AttackState) return;
    SampleAction(Action, FMath::Min(Now, ClipLength(Action)));
    if (Now >= ClipLength(Action))
    {
        FinishPounceMovement();
        RecoverySeconds = AttackState == EWolfState::Pounce ? PounceRecovery : BiteRecovery;
        EnterState(EWolfState::Recovery);
        if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
    }
}
void AWolfMonster::AlertPack()
{
    bPackAlertSent = true;
    if (!Target.IsValid()) return;
    for (TActorIterator<AWolfMonster> It(GetWorld()); It; ++It)
    {
        AWolfMonster* Other = *It;
        if (Other == this || Other->Dead() || Other->Target.IsValid() || FVector::DistSquared2D(GetActorLocation(), Other->GetActorLocation()) > FMath::Square(PackAlertRadius)) continue;
        // Share a last-known target; the existing perception/LOS rules still
        // determine whether it can attack. Receiving an alert never chains howls.
        Other->bHasAlerted = true;
        if (auto* AI = Cast<AMonsterAIController>(Other->GetController())) AI->RememberDamage(Target.Get());
    }
}
void AWolfMonster::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!HasAuthority())
    {
        if (Dead() && UsesCustomSchemeCDeath()) return;
        const auto* GS=GetWorld()->GetGameState();const double Now=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
        StateSeconds = NetworkStateStarted > 0. ? FMath::Max(0., Now - NetworkStateStarted) : 0.;
        if(State==EWolfState::Howl)SampleAction(TEXT("Howl"),FMath::Min(StateSeconds,ClipLength(TEXT("Howl"))));
        if(State==EWolfState::Bite||State==EWolfState::Pounce)
        {
            const FName Action=State==EWolfState::Pounce?TEXT("AttackPounce"):ResolveMeleeActionName();
            const float Windup=State==EWolfState::Pounce?PounceWindup:BiteWindup;
            if(StateSeconds>=Windup)
            {
                if(!bAttackAnimationStarted){bAttackAnimationStarted=true;if(auto* Anim=Animation())Anim->PlayTemplateAction(Action,true);}
                float T=StateSeconds-Windup;
                if(State==EWolfState::Pounce&&ActivePounceFlightSeconds>0.f&&T>PounceTravelStart)
                {const float Flight=T-PounceTravelStart;T=Flight<ActivePounceFlightSeconds?PounceTravelStart+Flight/ActivePounceFlightSeconds*(PounceTravelEnd-PounceTravelStart):PounceTravelEnd+Flight-ActivePounceFlightSeconds;}
                SampleAction(Action,FMath::Min(T,ClipLength(Action)));
            }
        }
        if (State == EWolfState::Dying && bWildlifeWolf && !CorpseRagdoll->HasSoftDeath())
        {
            SampleAction(TEXT("Death"), FMath::Min(StateSeconds, ClipLength(TEXT("Death"))));
            CorpseRagdoll->RecordDeathPose(GetMesh(), DeltaSeconds, true);
        }
        else if (State == EWolfState::Dying && SoftDeathLeadSeconds > 0.f)
        {
            SampleAction(TEXT("Death"), FMath::Min(SoftDeathLeadSeconds, StateSeconds));
        }
        return;
    }
    const float Previous = StateSeconds;
    StateSeconds += FMath::Max(0.f, DeltaSeconds);
    BiteCooldownLeft = FMath::Max(0.f, BiteCooldownLeft - DeltaSeconds);
    PounceCooldownLeft = FMath::Max(0.f, PounceCooldownLeft - DeltaSeconds);
    if (State == EWolfState::Dying)
    {
        if (UsesCustomSchemeCDeath()) return;
        const float End = ClipLength(TEXT("Death"));
        const bool bSoft = CorpseRagdoll->ShouldUseSoftBodyDeath(GetMesh());
        const float Handoff = bSoft
            ? (SoftDeathLeadSeconds > 0.f ? SoftDeathLeadSeconds : End * FMath::Clamp(DeathAnimationFraction, 0.f, 1.f))
            : FMath::Min(0.12f, End * FMath::Clamp(DeathAnimationFraction, 0.f, 1.f));
        const bool bTryPhysics = bUseRagdoll && !CorpseRagdoll->WasAttempted();
        SampleAction(TEXT("Death"), FMath::Min(StateSeconds, bTryPhysics ? Handoff : End));
        CorpseRagdoll->RecordDeathPose(GetMesh(), DeltaSeconds, true);
        if (bTryPhysics && StateSeconds >= Handoff) EnterRagdoll();
        if (State == EWolfState::Dying && (!bUseRagdoll || CorpseRagdoll->WasAttempted()) && StateSeconds >= End)
        {
            SampleAction(TEXT("Death"), End);
            CorpseRagdoll->FreezeAnimatedPose(GetMesh()); State = EWolfState::Ragdoll;
        }
        return;
    }
    if (State == EWolfState::Ragdoll) return;
    if (State == EWolfState::Stagger) { if (StateSeconds >= ReactionSeconds) Combat->FinishReaction(); return; }
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now < FleeUntil && !Combat->IsControlled() && !Combat->IsKnockedDown())
    {
        if (State != EWolfState::Flee)
        {
            bAttackConsumed = true;
            FinishPounceMovement();
            Target.Reset();
            EnterState(EWolfState::Flee);
            WildlifeAudio->Signal(EHillsAnimalSound::Alarm);
            if (auto* AI = Cast<AMonsterAIController>(GetController())) { AI->StopMovement(); AI->UpdateKnowledge(); }
            NextEscapeStep = 0.;
        }
        if (Now >= NextEscapeStep)
        {
            EscapeStep = GetActorLocation();
            if (auto* Wildlife = GetWorld()->GetSubsystem<UWildlifeSubsystem>())
                Wildlife->FindEscapeStep(*this, WildlifeThreat, EscapeStep);
            NextEscapeStep = Now + .45;
        }
        const FVector Offset = EscapeStep - GetActorLocation();
        if (Offset.SizeSquared2D() > FMath::Square(45.)) AddMovementInput(Offset.GetSafeNormal2D(), 1.f, true);
        return;
    }
    if (State == EWolfState::Flee && Now >= FleeUntil)
    {
        EnterState(EWolfState::Idle);
        if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
    }
    if (State == EWolfState::Recovery)
    {
        if (StateSeconds >= RecoverySeconds) { EnterState(EWolfState::Idle); if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge(); }
        return;
    }
    if (State == EWolfState::Bite || State == EWolfState::Pounce || State == EWolfState::Howl)
    {
        const auto* Vitals = Target.IsValid() ? Target->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
        if (!Target.IsValid() || (Vitals && Vitals->IsDead()))
        {
            bAttackConsumed = true; FinishPounceMovement(); RecoverySeconds = .2f; EnterState(EWolfState::Recovery); return;
        }
    }
    if (State == EWolfState::Howl)
    {
        SampleAction(TEXT("Howl"), FMath::Min(StateSeconds, ClipLength(TEXT("Howl"))));
        if (!bPackAlertSent && StateSeconds >= PackAlertTime) AlertPack();
        if (StateSeconds >= ClipLength(TEXT("Howl"))) { RecoverySeconds = .2f; EnterState(EWolfState::Recovery); }
        return;
    }
    if (State == EWolfState::Bite || State == EWolfState::Pounce) AdvanceAttack(Previous);
}
void AWolfMonster::InterruptAttack(float Seconds)
{
    if (!HasAuthority() || Dead()) return;
    bAttackConsumed = true; FinishPounceMovement();
    BiteCooldownLeft = FMath::Max(BiteCooldownLeft, .6f);
    ReactionSeconds = FMath::Max(.1f, Seconds);
    EnterState(EWolfState::Stagger);
    Combat->BeginReaction(ReactionSeconds);
}
void AWolfMonster::StartHitPresentation()
{
    if (bWildlifeWolf && !HasAuthority())
    {
        // Combat-component and actor RepNotifies can arrive in either order.
        // Never derive the remote direction from its uninitialized local hit vector.
        const auto* GS=GetWorld()->GetGameState();
        const double Now=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
        if (Dead() || !WildlifeHitPresentation.Revision || Now>WildlifeHitPresentation.StartedAt+WildlifeHitPresentation.Duration) return;
        ReactionAction=WildlifeHitPresentation.Action;
    }
    else
    {
        const FVector Incoming = Combat->IsParryReaction() ? Combat->GetParryDirection() : IncomingHitDirection;
        const float Side = FVector::DotProduct(-Incoming.GetSafeNormal2D(), GetActorRightVector());
        ReactionAction = Side > .4f ? TEXT("HitRight") : Side < -.4f ? TEXT("HitLeft") : TEXT("HitFront");
        if (bWildlifeWolf)
        {
            WildlifeHitPresentation.Action=ReactionAction;
            WildlifeHitPresentation.StartedAt=GetWorld()->GetTimeSeconds();
            WildlifeHitPresentation.Duration=FMath::Max(.1f,ReactionSeconds);
            ++WildlifeHitPresentation.Revision;
            ForceNetUpdate();
        }
    }
    if (auto* Anim = Animation())
    {
        Anim->PlayTemplateAction(ReactionAction, true);
        if (Combat->IsParryReaction()) Anim->FinishPoseTransition();
    }
}
void AWolfMonster::OnRep_WildlifeHitPresentation()
{
    if (!HasAuthority() && bWildlifeWolf && HasActorBegunPlay()) StartHitPresentation();
}
void AWolfMonster::SetHitPresentationTime(float Elapsed, float Remaining)
{
    // The source frontal recoil is deepest near .3 s. Preserve its recovery,
    // extending the held recoil instead of stretching the entire short clip.
    constexpr float Peak = .3f;
    const float Tail = FMath::Max(.01f, ClipLength(ReactionAction) - Peak);
    const float Time = Elapsed < Peak ? Elapsed : Remaining > Tail ? Peak : ClipLength(ReactionAction) - FMath::Max(0.f, Remaining);
    if (auto* Anim = Animation()) Anim->SetActionTime(Time);
}
void AWolfMonster::FinishHitReaction() { if (State != EWolfState::Stagger) return; RecoverySeconds = .15f; EnterState(EWolfState::Recovery); }
float AWolfMonster::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    if (!HasAuthority() || Dead() || Damage <= 0.f) return 0.f;
    IncomingHitDirection = Causer ? GetActorLocation() - Causer->GetActorLocation() : -GetActorForwardVector();
    if (Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& PtEv = static_cast<const FPointDamageEvent&>(Event);
        IncomingHitDirection = PtEv.ShotDirection;
        if (CorpseRagdoll)
        {
            CorpseRagdoll->SetDeathHitZone(MonsterRagdollPhysics::ClassifyHitZone(PtEv.HitInfo.BoneName));
        }
    }
    const float Requested = Damage;
    Damage = UDevelopmentTuningSubsystem::ShouldOneHitKill(this, EventInstigator, Causer) ? Health
        : CombatFormulaRuntime::MitigateMonster(this, Damage, Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr, Causer);
    const float Applied = FMath::Min(Health, FMath::Max(0.f, Damage));
    if (Applied <= 0.f) return 0.f;
    Health -= Applied;
    Super::TakeDamage(Applied, Event, EventInstigator, Causer);
    if (Health <= 0.f) Die(EventInstigator);
    else
    {
        if (bWildlifeWolf) WildlifeAudio->Signal(EHillsAnimalSound::Hurt);
        APawn* Attacker = MonsterTargeting::DamageSourcePawn(EventInstigator,Causer);
        if (bWildlifeWolf && Attacker && Attacker->IsPlayerControlled())
        {
            const auto* AI = Cast<AMonsterAIController>(GetController());
            if (AI && AI->IsReturningHome() && MonsterTargeting::CanAcquireOpponent(Attacker))
            {
                // The shot's hearing callback can precede or follow the actual hit.
                FleeUntil = -1.;
                ReturnHitGraceUntil = GetWorld()->GetTimeSeconds()+.5;
            }
            else RememberWildlifeThreat(Attacker->GetActorLocation());
        }
        Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
    }
    // Per-hit reporting: Verbose keeps automatic fire from flooding the log.
    UE_LOG(LogTemp, Verbose, TEXT("WOLF_DAMAGE target=%s requested=%.2f applied=%.2f health=%.2f/%.2f"), *GetName(), Requested, Applied, Health, MaxHealth);
    return Applied;
}
void AWolfMonster::RememberWildlifeThreat(const FVector& Source)
{
    if (!bWildlifeWolf || !HasAuthority() || Dead() || DistanceActivity->IsDistancePaused()) return;
    if (GetWorld()->GetTimeSeconds() < ReturnHitGraceUntil) return;
    WildlifeThreat = Source;
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now >= FleeUntil) WildlifeAudio->Signal(EHillsAnimalSound::Alarm);
    FleeUntil = Now + 6.;
}

void AWolfMonster::MulticastWildlifeGunHit_Implementation(FName Bone, FVector_NetQuantize Point,
    FVector_NetQuantizeNormal Direction, float Damage)
{
    if (Dead() || GetNetMode() == NM_DedicatedServer) return;
    FHitResult Hit;
    Hit.BoneName = Bone;
    Hit.ImpactPoint = Point;
    if (auto* Body = Cast<UMonsterIdleBreathingMeshComponent>(GetMesh())) Body->AddGunHitFeedback(Hit, Direction, Damage);
}
void AWolfMonster::ResumeWildlifeStateClock()
{
    // Remote clients sample attacks from absolute server time. Skip the time
    // spent asleep, just as the server's per-state accumulator did.
    NetworkStateStarted = GetWorld()->GetTimeSeconds() - StateSeconds;
}

void AWolfMonster::Die(AController* Killer)
{
    if (Dead()) return;
    if (bWildlifeWolf) DistanceActivity->LeaveForDeath();
    if (bWildlifeWolf) WildlifeAudio->Signal(EHillsAnimalSound::Death);
    SoftDeathLeadSeconds = ShouldPlaySoftDeathLeadIn()
        ? ClipLength(TEXT("Death")) * FMath::Clamp(DeathAnimationFraction, 0.f, 1.f) : 0.f;
    CorpseRagdoll->PrepareDeath(GetMesh());
    bAttackConsumed = true; Target.Reset(); FinishPounceMovement();
    EnterState(EWolfState::Dying);
    GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
    auto* Wildlife = bWildlifeWolf ? GetWorld()->GetSubsystem<UWildlifeSubsystem>() : nullptr;
    const auto* Wolf = Wildlife ? WildlifeCatalog::Get().Find(TEXT("wolf")) : nullptr;
    if (Wolf)
    {
        Wildlife->BeginCorpse(*this, *Wolf);
        Wildlife->DropLoot(*this, *Wolf, GetActorLocation());
    }
    else SetLifeSpan(FMath::Max(CorpseSeconds, ClipLength(TEXT("Death")) + 3.f));
    ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),Killer,this);
    ColdSteelSkills::AwardKillByOwner(GetGameInstance(),Killer,this,ExperienceReward);
}
void AWolfMonster::EnterRagdoll()
{
    if (State != EWolfState::Dying) return;
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        // Dedicated server owns zero corpse physics/rendering, yet MUST still replicate
        // Ragdoll state so remote clients hand off cleanly to M14SoftBodyDeath!
        State = EWolfState::Ragdoll;
        StateSeconds = 0.f;
        if (USkeletalMeshComponent* Body = GetMesh())
        {
            Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Body->SetComponentTickEnabled(false);
        }
        SetActorTickEnabled(false);
        ForceNetUpdate();
        return;
    }
    auto* Body = GetMesh();
    const FVector ImpactPush = IncomingHitDirection.GetSafeNormal2D() * 115.f;
    if (CorpseRagdoll->Start(Body, ImpactPush)) { State = EWolfState::Ragdoll; StateSeconds = 0.f; ForceNetUpdate(); }
}
void AWolfMonster::EndPlay(const EEndPlayReason::Type Reason)
{
    if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->StopMovement();
    Target.Reset(); bAttackConsumed = true;
    Super::EndPlay(Reason);
}
bool AWolfMonster::PrepareCombatPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
    if (!InMesh || !InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/Wolf/"))) return false;
    auto* Physics = InMesh->GetPhysicsAsset();
    if (!Physics || !Physics->GetPathName().StartsWith(TEXT("/Game/Monsters/Wolf/"))) return false;
    InMesh->SetEnablePerPolyCollision(false);
    Physics->Modify();
    for (const auto& Body : Physics->SkeletalBodySetups)
    {
        if (!Body) continue;
        Body->Modify();
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = PhysType_Default;
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.LinearDamping = 1.f;
        Body->DefaultInstance.AngularDamping = 3.f;
        Body->DefaultInstance.bUseCCD = true;
        Body->InvalidatePhysicsData(); Body->CreatePhysicsMeshes();
    }
    Physics->UpdateBodySetupIndexMap(); Physics->UpdateBoundsBodiesArray();
    Physics->MarkPackageDirty(); InMesh->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
