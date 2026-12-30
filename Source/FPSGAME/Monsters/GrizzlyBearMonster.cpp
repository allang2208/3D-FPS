#include "GrizzlyBearMonster.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterTargeting.h"
#include "MonsterTraits.h"
#include "QuadrupedAnimationTemplate.h"
#include "WildlifeSubsystem.h"
#include "WildlifeAnimal.h"
#include "WildlifeDistanceActivity.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"

namespace GrizzlyState
{
    static const FName Rush(TEXT("PounceRunIn"));
    static const FName Triple(TEXT("AttackTripleClaw")), Sweep(TEXT("AttackSingleSweep")), Pounce(TEXT("AttackPounce"));
    static const FName Fall(TEXT("Knockdown")), Down(TEXT("KnockdownIdle")), Rise(TEXT("GetUp"));
    static const FName DizzyIn(TEXT("StunEnter")), Dizzy(TEXT("StunLoop")), DizzyOut(TEXT("StunExit"));
    static const FName Light(TEXT("HitLight")), Medium(TEXT("HitMedium")), Heavy(TEXT("HitHeavy"));
    static const FName Death(TEXT("Death")), Fatal(TEXT("FatalFall")), GroundDeath(TEXT("DeathDowned"));
    static bool Terminal(FName F) {return F==Death || F==Fatal || F==GroundDeath;}
    static bool Stagger(FName F) {return F==Light || F==Medium || F==Heavy;}
    static bool Attacks(FName F) {return F==Triple || F==Sweep || F==Pounce || F==Rush;}
    static void Configure(AMonsterAIController* AI)
    {
        if(!AI)return;
        AI->WanderRadius=920.f;
        AI->MemorySeconds=14.f;
        AI->GroupAlertRadius=1350.f;
    }
}

AGrizzlyBearMonster::AGrizzlyBearMonster(const FObjectInitializer& Initializer)
    : Super(Initializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
    PrimaryActorTick.bCanEverTick=true;
    bReplicates=true;
    SetReplicateMovement(true);
    SetNetCullDistanceSquared(FMath::Square(14000.f));
    AIControllerClass=AMonsterAIController::StaticClass();
    AutoPossessAI=EAutoPossessAI::PlacedInWorldOrSpawned;
    bUseControllerRotationYaw=false;
    Combat=CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
    CreateDefaultSubobject<UWildlifeDistanceActivity>(TEXT("WildlifeDistanceActivity"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    Corpse=CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("GrizzlyCorpse"));
    Corpse->bAllowClientPresentation=true;
    Corpse->OverrideMassKg=285.f;
    GetCapsuleComponent()->InitCapsuleSize(GrizzlyTuning::BodyRadius,GrizzlyTuning::HalfHeight);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
    BaseEyeHeight=109.f*GrizzlyTuning::Size-GrizzlyTuning::HalfHeight;
    USkeletalMeshComponent* MeshComp=GetMesh();
    MeshComp->SetRelativeScale3D(FVector(GrizzlyTuning::Size));
    MeshComp->SetRelativeLocation(FVector(0,0,-GrizzlyTuning::HalfHeight-2.15f));
    MeshComp->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    MeshComp->SetCollisionObjectType(ECC_Pawn);
    MeshComp->SetCollisionResponseToAllChannels(ECR_Ignore);
    MeshComp->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    MeshComp->SetAnimInstanceClass(UQuadrupedTemplateAnimInstance::StaticClass());
    MeshComp->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    MeshComp->BoundsScale=1.5f;
    if(auto* Move=Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement()))
    {
        Move->ConfigureWideBodyStairs(GrizzlyTuning::NavRadius,GrizzlyTuning::NavHeight);
        Move->MaxStepHeight=40.f;
        Move->SetWalkableFloorAngle(48.f);
        Move->bCanWalkOffLedges=false;
        Move->bOrientRotationToMovement=true;
        Move->MaxWalkSpeed=RunSpeed;
        Move->MaxAcceleration=1650.f*GrizzlyTuning::Size;
        Move->BrakingDecelerationWalking=1950.f*GrizzlyTuning::Size;
        Move->RotationRate=FRotator(0,390,0);
    }
    Tags.AddUnique(TEXT("Enemy"));
    Tags.AddUnique(TEXT("GrizzlyBear"));
}

void AGrizzlyBearMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AGrizzlyBearMonster,Clock);
    DOREPLIFETIME(AGrizzlyBearMonster,Health);
    DOREPLIFETIME(AGrizzlyBearMonster,MaxHealth);
}

void AGrizzlyBearMonster::BeginPlay()
{
    Home=GetActorLocation();
    LoadPresentation(); // The mesh must exist before the contact subsystem attaches camera shields.
    // Keep live hit bodies updated on the authority even for remote fights.
    // DistanceActivity snapshots this policy in its own BeginPlay.
    if(!HasAuthority())
        GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    Super::BeginPlay();
    if(HasAuthority())
    {
        MaxHealth=FMath::Max(1.f,MaxHealth*float(MonsterCoreStats::HealthMultiplier()));
        Health=MaxHealth;
        GrizzlyState::Configure(Cast<AMonsterAIController>(GetController()));
    }
    MonsterTraits::ApplyActorTraitTags(this);
    if(auto* Status=FindComponentByClass<UCombatStatusFormula>())Combat->CacheStatusComponent(Status);
    if(auto* Anim=Cast<UQuadrupedTemplateAnimInstance>(GetMesh()->GetAnimInstance()))
    {
        Anim->SetAnimationSet(Motions);
        // The action set still contains the original metre-scale strides.
        Anim->bUseOwnerVelocity=false;
        Anim->ManualSpeed=float(GetVelocity().Size2D())/GrizzlyTuning::Size;
    }
    BreathLeft=FMath::FRandRange(1.5f,4.5f);
    ShowState();
}

void AGrizzlyBearMonster::PossessedBy(AController* NewController)
{
    Super::PossessedBy(NewController);
    GrizzlyState::Configure(Cast<AMonsterAIController>(NewController));
}

void AGrizzlyBearMonster::EndPlay(const EEndPlayReason::Type Reason)
{
    if(auto* Sub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)Sub->UnregisterEntity(this);
    Super::EndPlay(Reason);
}

double AGrizzlyBearMonster::Now() const
{
    const AGameStateBase* GS=GetWorld()->GetGameState();
    return GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
}
float AGrizzlyBearMonster::Age() const
{
    if(Clock.PausedAt>=0.f)return Clock.PausedAt;
    const float T=FMath::Max(0.f,float(Now()-Clock.Start)*Clock.Rate);
    return Clock.Action==GrizzlyState::Pounce?GrizzlyTuning::ClipTime(T,Clock.AirScale):T;
}

bool AGrizzlyBearMonster::IsMonsterDead() const {return Health<=0.f || GrizzlyState::Terminal(Clock.Action);}
bool AGrizzlyBearMonster::Attacking() const {return GrizzlyState::Attacks(Clock.Action);}
bool AGrizzlyBearMonster::IsMonsterBusy() const {return !Clock.Action.IsNone() || IsMonsterDead();}
bool AGrizzlyBearMonster::IsMonsterKnockedDown() const
{
    return Clock.Action==GrizzlyState::Fall || Clock.Action==GrizzlyState::Down || Clock.Action==GrizzlyState::Rise;
}
bool AGrizzlyBearMonster::Immobilized() const
{
    const auto* S=Combat->ResolveStatusComponent();
    return S && S->BlocksMovement();
}
bool AGrizzlyBearMonster::IsMonsterControlled() const
{
    if(IsMonsterBusy() && !Attacking())return true;
    const auto* S=Combat->ResolveStatusComponent();
    return Combat->bStunned || (S && (S->IsFrozen() || S->IsPetrified() || S->IsStunned()));
}
bool AGrizzlyBearMonster::GetMonsterVitals(float& HP,float& Maximum,FText& Name) const
{
    HP=Health; Maximum=MaxHealth; Name=DisplayName; return true;
}
FVector AGrizzlyBearMonster::GetPawnViewLocation() const {return GetActorLocation()+FVector(0,0,BaseEyeHeight);}
void AGrizzlyBearMonster::SetMonsterTarget(APawn* Target){Tracked=Target;}
void AGrizzlyBearMonster::SetMonsterLocomotion(bool Moving,bool Returning)
{
    if(IsMonsterBusy())return;
    bReturningHome=Returning;
    const auto* S=Combat->ResolveStatusComponent();
    auto* Move=GetCharacterMovement();
    Move->bOrientRotationToMovement=true;
    // The movement component applies its existing 0.5 idle multiplier.
    const auto* AI=Cast<AMonsterAIController>(GetController());
    const bool Patrolling=AI && AI->IsWandering() && ActorHasTag(TEXT("WildlifeSpawned"));
    const float Speed=(Returning || Patrolling)?GrizzlyTuning::ReturnSpeed:RunSpeed;
    Move->MaxWalkSpeed=Immobilized()?0.f:Speed*(S?FMath::Clamp(S->MovementMultiplier(),.15f,1.5f):1.f);
}

void AGrizzlyBearMonster::OnMonsterReachedHome()
{
    if(!HasAuthority()||IsMonsterDead())return;
    Tracked.Reset();
    Health=MaxHealth;
    Combat->ResetToughnessOnReturnHome();
    CancelMonsterAttack();
    SetMonsterLocomotion(false,false);
}

void AGrizzlyBearMonster::Enter(FName Action,float Speed,float StartKey)
{
    if(!HasAuthority()||GrizzlyState::Terminal(Clock.Action))return;
    Clock.Action=Action;
    Clock.Start=Now()-StartKey/(60.*Speed);
    if(Action!=GrizzlyState::Pounce)Clock.AirScale=1.f;
    Clock.Rate=Speed;
    Clock.PausedAt=-1.f;
    ++Clock.Serial;
    HitBits=0;
    LastFrame=StartKey>0.f?StartKey:-1.f;
    TravelRemainder=LostTravel=MovedCM=0.f;
    if(!Attacking())StrikeTarget.Reset();
    if(!Action.IsNone())
    {
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->StopMovement();
        GetCharacterMovement()->bOrientRotationToMovement=false;
        GetCharacterMovement()->StopMovementImmediately();
        ConsumeMovementInputVector();
    }
    else SetMonsterLocomotion(false,false);
    ShowState();
    ForceNetUpdate();
}

void AGrizzlyBearMonster::OnRep_Clock()
{
    if(HasActorBegunPlay())ShowState();
}

void AGrizzlyBearMonster::ShowState()
{
    if(GrizzlyState::Terminal(Clock.Action))OnDeath();
    if(auto* Anim=Cast<UQuadrupedTemplateAnimInstance>(GetMesh()->GetAnimInstance()))
    {
        if(Anim->AnimationSet!=Motions)Anim->SetAnimationSet(Motions);
        if(Clock.Action.IsNone() || Clock.Action==GrizzlyState::Rush)Anim->ResumeLocomotion(.12f);
        else
        {
            if(VisualSerial!=Clock.Serial || Anim->ActiveAction!=Clock.Action)
            {
                Anim->PlayTemplateAction(Clock.Action,true);
                // The run-in hands off at key 27. Blend from the running pose
                // using time since the handoff, not the skipped wind-up.
                const float T=Age();
                const float Skip=GrizzlyTuning::FirstRunKey/60.f;
                Anim->SyncPoseTransition(Clock.Action==GrizzlyState::Pounce && T>=Skip?T-Skip:T);
            }
            Anim->SetActionTime(Age());
        }
        VisualSerial=Clock.Serial;
    }
}

void AGrizzlyBearMonster::Resume()
{
    if(!HasAuthority()||IsMonsterDead())return;
    Enter(NAME_None);
    if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->UpdateKnowledge();
}

void AGrizzlyBearMonster::CancelMonsterAttack()
{
    if(HasAuthority() && Attacking() && !IsMonsterDead())Resume();
}

void AGrizzlyBearMonster::InterruptMonsterAttack(float Seconds)
{
    using namespace GrizzlyState;
    if(!HasAuthority() || IsMonsterDead())return;
    if(IsMonsterKnockedDown()){ExtendMonsterKnockdownControl(Seconds);return;}
    ControlSeconds=FMath::Max(.16f,Seconds);
    const bool Long=Combat->bStunned || Combat->StunSecondsRemaining()>0.f || Seconds>=.85f;
    if(Long)
    {
        Enter(DizzyIn,1.5f);
        MulticastBeat(TEXT("Dazed"),GetActorLocation(),FVector::UpVector,0.f);
    }
    else
    {
        const FName Flinch=Seconds<.32f?Light:(Seconds<.61f?Medium:Heavy);
        Enter(Flinch,1.35f);
    }
}

void AGrizzlyBearMonster::FinishMonsterHitReaction()
{
    using namespace GrizzlyState;
    if(!HasAuthority() || IsMonsterDead() || IsMonsterKnockedDown())return;
    if(Stagger(Clock.Action))Resume();
    else if(Clock.Action==DizzyIn || Clock.Action==Dizzy)
    {
        if(!Combat->bStunned)Enter(DizzyOut,2.4f);
    }
}

bool AGrizzlyBearMonster::TryStartMonsterKnockdown(APawn* Attacker,const FVector& VelocityCM,float Seconds)
{
    using namespace GrizzlyState;
    if(!HasAuthority() || IsMonsterDead())return false;
    if(IsMonsterKnockedDown() && Clock.Action!=Rise){ExtendMonsterKnockdownControl(Seconds);return true;}
    DownSeconds=FMath::Max(.15f,Seconds);
    Enter(Fall);
    if(!VelocityCM.IsNearlyZero())LaunchCharacter(VelocityCM,true,true);
    return true;
}

void AGrizzlyBearMonster::ExtendMonsterKnockdownControl(float Seconds)
{
    if(Clock.Action==GrizzlyState::Fall)DownSeconds=FMath::Max(DownSeconds,Seconds);
    if(Clock.Action==GrizzlyState::Down)DownSeconds=FMath::Max(DownSeconds,Age()+Seconds);
}

void AGrizzlyBearMonster::OnDeath()
{
    if(bDeadVisual)return;
    bDeadVisual=true;
    if(auto* Activity=FindComponentByClass<UWildlifeDistanceActivity>())Activity->LeaveForDeath();
    if(auto* Contact=GetWorld()->GetSubsystem<UEntityContactSubsystem>())Contact->UnregisterEntity(this);
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetCharacterMovement()->DisableMovement();
    GetMesh()->bEnableUpdateRateOptimizations=false;
    GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
}

float AGrizzlyBearMonster::TakeDamage(float Damage,const FDamageEvent& Event,AController* Source,AActor* Causer)
{
    using namespace GrizzlyState;
    if(!HasAuthority() || IsMonsterDead() || Damage<=0.f)return 0.f;
    Damage=UDevelopmentTuningSubsystem::ShouldOneHitKill(this,Source,Causer)?Health:
        CombatFormulaRuntime::MitigateMonster(this,Damage,Event.DamageTypeClass?Event.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr,Causer);
    const float Applied=FMath::Clamp(Damage,0.f,Health);
    if(Applied<=0.f)return 0.f;
    if(auto* Activity=FindComponentByClass<UWildlifeDistanceActivity>(); Activity && Activity->IsDistancePaused())
        Activity->SetDistancePaused(false);
    Health-=Applied;
    Super::TakeDamage(Applied,Event,Source,Causer);
    if(Health>0.f)
    {
        APawn* Attacker=Source?Source->GetPawn().Get():Cast<APawn>(Causer);
        Combat->ReceiveHit(Applied,Attacker,MonsterToughness::FormOf(Event.DamageTypeClass));
        if(Now()>=NextPain)
        {
            NextPain=Now()+.46;
            MulticastBeat(Applied>MaxHealth*.065f?TEXT("PainHeavy"):TEXT("Pain"),GetActorLocation(),FVector::UpVector,0.f);
        }
    }
    else if(!GrizzlyState::Terminal(Clock.Action))
    {
        const bool bDown=Clock.Action==Down || (Clock.Action==Rise && Age()<.45f) || (Clock.Action==Fall && Age()>=1.6f);
        const bool bFalling=Clock.Action==Fall;
        const float FallAge=bFalling?Age():0.f;
        Enter(bDown?GroundDeath:(bFalling?Fatal:Death));
        if(bFalling && !bDown){Clock.Start-=FallAge; ShowState();}
        Tracked.Reset();
        MulticastBeat(TEXT("Death"),GetActorLocation(),FVector::UpVector,0.f);
        // Wildlife owns the den and corpse lifetime. NotifyKillByOwner
        // routes the one leather roll through the common monster death path,
        // including on maps which have no wildlife subsystem.
        auto* Wildlife=GetWorld()->GetSubsystem<UWildlifeSubsystem>();
        const auto* Species=Wildlife?WildlifeCatalog::Get().Find(TEXT("grizzly_bear")):nullptr;
        if(Species)Wildlife->BeginCorpse(*this,*Species);
        else SetLifeSpan(CorpseSeconds);
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->UpdateKnowledge();
        ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),Source,this);
        ColdSteelSkills::AwardKillByOwner(GetGameInstance(),Source,this,ExperienceReward);
    }
    return Applied;
}

void AGrizzlyBearMonster::RunAuthority(float Dt)
{
    using namespace GrizzlyState;
    if(IsMonsterDead())return;
    const auto* Status=Combat->ResolveStatusComponent();
    const bool bImmobile=Status && (Status->IsFrozen()||Status->IsPetrified());
    if(bImmobile)
    {
        if(Attacking())CancelMonsterAttack();
        if(Clock.PausedAt<0.f)
        {
            Clock.PausedAt=Age();
            GetCharacterMovement()->StopMovementImmediately();
            ForceNetUpdate();
        }
        return;
    }
    if(Clock.PausedAt>=0.f)
    {
        Clock.Start=Now()-Clock.PausedAt/Clock.Rate;
        Clock.PausedAt=-1.f;
        ForceNetUpdate();
    }
    const bool bStun=Combat->bStunned || (Status && Status->IsStunned());
    const FName Phase=Clock.Action;
    if(bStun && !IsMonsterKnockedDown() && Phase!=DizzyIn && Phase!=Dizzy)
    {
        InterruptMonsterAttack(FMath::Max(.9f,Combat->StunSecondsRemaining()));
        return;
    }
    if(!Immobilized() && (Phase.IsNone() || Phase==Triple || Phase==Sweep))
        YieldSpace(Attacking()?StrikeTarget.Get():Tracked.Get(),Dt);
    if(Phase.IsNone())
    {
        if(bWasBound!=Immobilized())
        {
            bWasBound=Immobilized();
            SetMonsterLocomotion(false,bReturningHome);
            if(bWasBound)GetCharacterMovement()->StopMovementImmediately();
        }
        return;
    }
    if(Attacking())
    {
        if(Immobilized() && (Phase==Pounce || Phase==Rush)){CancelMonsterAttack();return;}
        if(Phase==Rush){UpdateRush(Dt);return;}
        UpdateAttack(Dt,Age()*60.f);
        return;
    }
    const float T=Age();
    if(Phase==Fall)
    {
        if(LastFrame<66.f && T*60.f>=66.f)MulticastBeat(TEXT("Fall"),GetActorLocation(),FVector::UpVector,0);
        LastFrame=T*60.f;
        if(T>=1.9f && !GetCharacterMovement()->IsFalling())Enter(Down);
    }
    else if(Phase==Down && T>=DownSeconds && !bStun)
    {
        Enter(Rise);
        MulticastBeat(TEXT("Rise"),GetActorLocation(),FVector::UpVector,0);
    }
    else if(Phase==Rise && T>=2.9f)Resume();
    else if(Phase==DizzyIn && T>=1.1f)
    {
        ControlSeconds=FMath::Max(0.f,ControlSeconds-T/Clock.Rate);
        Enter(Dizzy);
    }
    else if(Phase==Dizzy && !bStun && T>=ControlSeconds)Enter(DizzyOut,2.4f);
    else if(Phase==DizzyOut && T>=1.8f)Resume();
    else if(Stagger(Phase) && T/Clock.Rate>=ControlSeconds)Resume();
}

void AGrizzlyBearMonster::Tick(float Dt)
{
    Super::Tick(Dt);
    if(HasAuthority())RunAuthority(Dt);
    if(auto* Gait=Cast<UQuadrupedTemplateAnimInstance>(GetMesh()->GetAnimInstance()))
        Gait->ManualSpeed=(Clock.Action==GrizzlyState::Rush?GrizzlyTuning::RushSpeed:float(GetVelocity().Size2D()))/GrizzlyTuning::Size;
    if(!Clock.Action.IsNone() && Clock.Action!=GrizzlyState::Rush)
    {
        const float T=Age();
        if(auto* Anim=Cast<UQuadrupedTemplateAnimInstance>(GetMesh()->GetAnimInstance()))Anim->SetActionTime(T);
        if(GrizzlyState::Terminal(Clock.Action))
        {
            const UAnimSequence* Clip=Motions?Motions->FindSequence(Clock.Action):nullptr;
            const float Length=Clip?Clip->GetPlayLength():3.f;
            if(HasAuthority() && LastFrame<0 && T>=Length*.5f)
            {
                LastFrame=0.f;
                MulticastBeat(TEXT("Fall"),GetActorLocation(),FVector::UpVector,0.f);
            }
            if(!bCorpseAttempted && T>=Length*MonsterCombatTuning::DeathAnimationFraction)
            {
                bCorpseAttempted=true;
                if(GetNetMode()!=NM_DedicatedServer && Corpse->TryStartSoftDeath(GetMesh()))return;
            }
            if(T>=Length && RockAge>1.1f)
            {
                GetMesh()->bPauseAnims=true;
                SetActorTickEnabled(false);
            }
        }
    }
    if(GetNetMode()!=NM_DedicatedServer)
    {
        if(RockAge<1.1f)UpdateStones(Dt);
        if(Clock.Action.IsNone()&&!IsMonsterDead()&&!IsMonsterControlled())
        {
            const float Speed=GetVelocity().Size2D();
            BreathLeft-=Dt;
            if(BreathLeft<=0)
            {
                PlayCue(TEXT("Breath"),GetActorLocation());
                BreathLeft=FMath::FRandRange(4.4f,7.3f);
            }
            if(Speed>55 && GetCharacterMovement()->IsMovingOnGround())
            {
                StepLeft-=Dt;
                if(StepLeft<=0)
                {
                    PlayCue(TEXT("Step"),GetActorLocation()-FVector(0,0,GrizzlyTuning::HalfHeight-12.f));
                    StepLeft=FMath::Clamp(105.f*GrizzlyTuning::Size/Speed,.18f,.47f);
                }
            }
        }
    }
}
