#include "BriarHoodMonster.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpseRagdollComponent.h"
#include "FatZombieAnimInstance.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"

namespace BriarAssets
{
    constexpr const TCHAR* Mesh=TEXT("/Game/Monsters/BriarHood/SK_BriarHood.SK_BriarHood");
    constexpr const TCHAR* Motion[]={TEXT("Idle"),TEXT("Walk"),TEXT("Run"),TEXT("Hit"),TEXT("Stun"),
        TEXT("Knockdown"),TEXT("GetUp"),TEXT("Death"),TEXT("AttackClip"),TEXT("AttackRush"),TEXT("AttackFlurry")};
    constexpr const TCHAR* Audio[]={TEXT("StepA"),TEXT("StepB"),TEXT("Lift"),TEXT("Open"),TEXT("Draw"),
        TEXT("Slice"),TEXT("Snip"),TEXT("Finish"),TEXT("Contact"),TEXT("Chain"),TEXT("Drive"),
        TEXT("Rush"),TEXT("Brake"),TEXT("Grunt"),TEXT("Fall"),TEXT("Body"),TEXT("Drop"),TEXT("Breath")};
    FSoftObjectPath Path(const TCHAR* Id,bool bAudio)
    {
        const FString Name=FString(bAudio?TEXT("S_BriarHood_"):TEXT("A_BriarHood_"))+Id;
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/BriarHood/%s/%s.%s"),
            bAudio?TEXT("Audio"):TEXT("Animations"),*Name,*Name));
    }
}

ABriarHoodMonster::ABriarHoodMonster(const FObjectInitializer& Init)
    : Super(Init.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick=true;
    bReplicates=true;
    SetReplicateMovement(true);
    SetNetCullDistanceSquared(FMath::Square(7500.f));
    AIControllerClass=AMonsterAIController::StaticClass();
    AutoPossessAI=EAutoPossessAI::PlacedInWorldOrSpawned;
    Combat=CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    Corpse=CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("Corpse"));
    Corpse->Rig=EMonsterCorpseRig::Humanoid;
    Corpse->bAllowClientPresentation=true;
    Corpse->bEnableMuscleDecay=true;
    GetCapsuleComponent()->InitCapsuleSize(34.f,96.f);
    GetMesh()->SetRelativeLocation(FVector(0,0,-98.15f));
    GetMesh()->SetRelativeRotation(FRotator(0,-90,0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    GetMesh()->SetCollisionObjectType(ECC_Pawn);
    GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
    GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    GetMesh()->bReceivesDecals=false;
    GetMesh()->bAffectDistanceFieldLighting=false;
    GetMesh()->bVisibleInRayTracing=false;
    GetMesh()->bEnableUpdateRateOptimizations=true;
    bUseControllerRotationYaw=false;
    auto* Move=GetCharacterMovement();
    Move->bOrientRotationToMovement=true;
    Move->RotationRate=FRotator(0,360,0);
    Move->MaxWalkSpeed=330.f;
    Move->bCanWalkOffLedges=false;
    Move->MaxStepHeight=40.f;
    Tags.Add(TEXT("Enemy"));
    Tags.Add(TEXT("BriarHood"));
    Tags.Add(TEXT("Trait.Humanoid"));
}

void ABriarHoodMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(BriarAssets::Mesh));
    for(const TCHAR* Id:BriarAssets::Motion)Out.AddUnique(BriarAssets::Path(Id,false));
    if(bIncludeVisuals)for(const TCHAR* Id:BriarAssets::Audio)Out.AddUnique(BriarAssets::Path(Id,true));
}

void ABriarHoodMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABriarHoodMonster,Health);
    DOREPLIFETIME(ABriarHoodMonster,MaxHealth);
    DOREPLIFETIME(ABriarHoodMonster,Cue);
}

double ABriarHoodMonster::Clock() const
{
    const double Local=GetWorld()->GetTimeSeconds();
    const auto* GS=GetWorld()->GetGameState();
    const double Global=GS?GS->GetServerWorldTimeSeconds():Local;
    if(HasAuthority()||ReceivedSampleAt<0.)return Global;
    // The global moving average can be several seconds off after streaming stalls.
    // Keep progressing on local game time, with only small network phase corrections.
    const double Anchor=Cue.Start+double(Cue.SampleMs)*.001+FMath::Max(0.,Local-ReceivedSampleAt);
    return Global>=Anchor-.04&&Global<=Anchor+.14?FMath::Max(Anchor,Global):Anchor;
}

void ABriarHoodMonster::BeginPlay()
{
    Home=GetActorLocation();
    if(HasAuthority())
    {
        Health=MaxHealth=FMath::Max(1.f,MaxHealth*float(MonsterCoreStats::HealthMultiplier()));
        Cue.Start=Clock();
    }
    Super::BeginPlay();
    // Evaluate the pose after this frame's replicated clock and audio crossings.
    GetMesh()->AddTickPrerequisiteActor(this);
    TArray<FSoftObjectPath> Assets;
    GatherAssetPaths(Assets,GetNetMode()!=NM_DedicatedServer);
    #if WITH_EDITOR
    // The standalone combat commandlet has no engine frame loop for deferred streamable delegates.
    if (IsRunningCommandlet() && FParse::Param(FCommandLine::Get(),TEXT("LiveMelee")))
    {
        Loading=UAssetManager::GetStreamableManager().RequestSyncLoad(Assets);
        AssetsReady();
        return;
    }
    #endif
    Loading=UAssetManager::GetStreamableManager().RequestAsyncLoad(Assets,
        FStreamableDelegate::CreateUObject(this,&ABriarHoodMonster::AssetsReady));
}

void ABriarHoodMonster::EndPlay(const EEndPlayReason::Type Reason)
{
    if(Loading)Loading->CancelHandle();
    Loading.Reset();
    if(IsValid(ActionVoice))ActionVoice->Stop();
    Super::EndPlay(Reason);
}

void ABriarHoodMonster::AssetsReady()
{
    if(IsActorBeingDestroyed())return;
    auto* Skin=Cast<USkeletalMesh>(FSoftObjectPath(BriarAssets::Mesh).ResolveObject());
    if(!Skin){UE_LOG(LogTemp,Error,TEXT("BriarHood mesh unavailable"));return;}
    for(const TCHAR* Id:BriarAssets::Motion)
        Clips.Add(Cast<UAnimSequence>(BriarAssets::Path(Id,false).ResolveObject()));
    if(GetNetMode()!=NM_DedicatedServer)
    {
        for(const TCHAR* Id:BriarAssets::Audio)
            Waves.Add(FName(Id),Cast<USoundBase>(BriarAssets::Path(Id,true).ResolveObject()));
        Attenuation=NewObject<USoundAttenuation>(this);
        Attenuation->Attenuation.bSpatialize=true;
        Attenuation->Attenuation.bAttenuate=true;
        Attenuation->Attenuation.DistanceAlgorithm=EAttenuationDistanceModel::NaturalSound;
        Attenuation->Attenuation.AttenuationShapeExtents=FVector(165.f);
        Attenuation->Attenuation.FalloffDistance=2050.f;
    }
    // Derive forward from the actual imported feet, independent of FBX axis conversion.
    const auto& Ref=Skin->GetRefSkeleton();
    TArray<FTransform> Rest=Ref.GetRefBonePose();
    for(int32 I=0;I<Rest.Num();++I)
        if(Ref.GetParentIndex(I)>=0)Rest[I]*=Rest[Ref.GetParentIndex(I)];
    FVector Forward=FVector::ZeroVector;
    for(const TCHAR* Suffix:{TEXT("_l"),TEXT("_r")})
    {
        const int32 Foot=Ref.FindBoneIndex(FName(*(FString(TEXT("foot"))+Suffix)));
        const int32 Toe=Ref.FindBoneIndex(FName(*(FString(TEXT("ball"))+Suffix)));
        if(Foot!=INDEX_NONE&&Toe!=INDEX_NONE)Forward+=Rest[Toe].GetLocation()-Rest[Foot].GetLocation();
    }
    if(!Forward.IsNearlyZero())GetMesh()->SetRelativeRotation(FRotator(0,-Forward.Rotation().Yaw,0));
    CacheInitialMeshOffset(GetMesh()->GetRelativeLocation(),GetMesh()->GetRelativeRotation());
    GetMesh()->SetSkeletalMesh(Skin);
    GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    GetMesh()->VisibilityBasedAnimTickOption=HasAuthority()?EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones:
        EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
    Combat->HitClip=Clips[int32(EBriarAction::Hit)];
    bLoaded=true;
    Loading.Reset();
    OnRep_Cue();
}

bool ABriarHoodMonster::Attacking() const {return Cue.Action>=EBriarAction::AttackClip;}
bool ABriarHoodMonster::IsMonsterKnockedDown() const
{
    return Cue.Action==EBriarAction::Knockdown||Cue.Action==EBriarAction::GetUp;
}
bool ABriarHoodMonster::IsMonsterControlled() const
{
    if(IsMonsterKnockedDown()||Cue.Action==EBriarAction::Hit||Cue.Action==EBriarAction::Stun)return true;
    const auto* Status=Combat->ResolveStatusComponent();
    return Combat->StunSecondsRemaining()>0.f||(Status&&(Status->IsFrozen()||Status->IsStunned()||Status->IsPetrified()));
}
bool ABriarHoodMonster::IsMonsterBusy() const
{
    return !bLoaded||Attacking()||IsMonsterDead()||IsMonsterControlled();
}
bool ABriarHoodMonster::GetMonsterVitals(float& Current,float& Maximum,FText& Name) const
{
    Current=Health;Maximum=MaxHealth;Name=FText::FromString(TEXT("枯枝兜帽"));return true;
}
void ABriarHoodMonster::SetMonsterTarget(APawn* Pawn)
{
    if(Target.Get()!=Pawn)Steering.Reset();
    Target=Pawn;
}
void ABriarHoodMonster::SetMonsterLocomotion(bool bMoving,bool bReturning)
{
    if(!HasAuthority()||IsMonsterBusy())return;
    const auto* AI=Cast<AMonsterAIController>(GetController());
    const bool bWandering=AI&&AI->IsWandering();
    GetCharacterMovement()->MaxWalkSpeed=bReturning?100.f:330.f;
    const EBriarAction Next=bMoving?((bReturning||bWandering)?EBriarAction::Walk:EBriarAction::Run):EBriarAction::Idle;
    if(Cue.Action!=Next)Enter(Next);
}
void ABriarHoodMonster::OnMonsterReachedHome()
{
    if(!HasAuthority()||IsMonsterDead())return;
    Health=MaxHealth;Target.Reset();
    if(!IsMonsterControlled())Enter(EBriarAction::Idle);
}

void ABriarHoodMonster::Enter(EBriarAction Action,bool bFromGround)
{
    if(!HasAuthority()||Cue.Action==EBriarAction::Death)return;
    if(Attacking())
    {
        RushHits.Reset();StrikeTarget.Reset();Steering.Reset();
        GetCharacterMovement()->bOrientRotationToMovement=true;
    }
    Cue.Action=Action;Cue.Start=Clock();++Cue.Serial;Cue.bAlreadyDown=bFromGround;
    Cue.RushStoppedAt=-1.f;
    Cue.SampleMs=0;
    Cue.LastBeatPlusOne=0;
    Cue.ContactMs=0;
    Cue.ContactPoint=FVector::ZeroVector;
    ConfirmedMask=0;
    PreviousTime=0.f;
    if(Action>=EBriarAction::Hit)
    {
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->StopMovement();
        auto* Move=GetCharacterMovement();
        if(Move->IsMovingOnGround())Move->StopMovementImmediately();
        Move->bOrientRotationToMovement=false;
    }
    else GetCharacterMovement()->bOrientRotationToMovement=true;
    if(Action==EBriarAction::Death)
    {
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Target.Reset();
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->UpdateKnowledge();
        SetLifeSpan(32.f);
    }
    ForceNetUpdate();
    OnRep_Cue();
}
void ABriarHoodMonster::CancelMonsterAttack()
{
    if(HasAuthority()&&Attacking())Enter(EBriarAction::Idle);
}
void ABriarHoodMonster::InterruptMonsterAttack(float Seconds)
{
    if(!HasAuthority()||IsMonsterDead())return;
    if(IsMonsterKnockedDown()){ExtendMonsterKnockdownControl(Seconds);return;}
    const auto* Status=Combat->ResolveStatusComponent();
    const bool bStun=Combat->StunSecondsRemaining()>0.f||(Status&&Status->IsStunned());
    ReleaseAt=FMath::Max(ReleaseAt,Clock()+FMath::Max(.12f,Seconds));
    if(bStun&&Cue.Action==EBriarAction::Stun)return;
    Enter(bStun?EBriarAction::Stun:EBriarAction::Hit);
}
void ABriarHoodMonster::FinishMonsterHitReaction()
{
    if(!HasAuthority()||IsMonsterDead()||Clock()<ReleaseAt)return;
    if(Cue.Action==EBriarAction::Hit||Cue.Action==EBriarAction::Stun)Enter(EBriarAction::Idle);
}
bool ABriarHoodMonster::TryStartMonsterKnockdown(APawn* Attacker,const FVector& VelocityImpulse,float DownSeconds)
{
    if(!HasAuthority()||IsMonsterDead())return false;
    if(IsMonsterKnockedDown()){ExtendMonsterKnockdownControl(DownSeconds);return true;}
    ReleaseAt=Clock()+1.3+FMath::Max(0.f,DownSeconds);
    Enter(EBriarAction::Knockdown);
    if(!VelocityImpulse.IsNearlyZero())LaunchCharacter(VelocityImpulse,true,true);
    if(auto* AI=Cast<AMonsterAIController>(GetController());AI&&IsValid(Attacker))AI->RememberDamage(Attacker);
    return true;
}
void ABriarHoodMonster::ExtendMonsterKnockdownControl(float Seconds)
{
    if(HasAuthority()&&IsMonsterKnockedDown())ReleaseAt=FMath::Max(ReleaseAt,Clock()+Seconds);
}

void ABriarHoodMonster::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!bLoaded)return;
    const double Now=Clock();
    const float Age=FMath::Max(0.f,float(Now-Cue.Start));
    if(HasAuthority()&&GetNetMode()!=NM_Standalone&&Cue.Action>=EBriarAction::Hit&&
        Age<3.5f&&Age*1000.f>=Cue.SampleMs+200)
    {
        Cue.SampleMs=uint16(FMath::RoundToInt(Age*1000.f));
    }
    if(HasAuthority()&&!IsMonsterDead())
    {
        const auto* Status=Combat->ResolveStatusComponent();
        const bool bPinned=Status&&(Status->IsFrozen()||Status->IsPetrified());
        const bool bStunned=Combat->StunSecondsRemaining()>0.f||(Status&&Status->IsStunned());
        if(Attacking())
        {
            if(bPinned||bStunned)InterruptMonsterAttack(.2f);
            else
            {
                const uint16 Before=Cue.Serial;
                StepAttack(PreviousTime,Age,Dt);
                if(Before==Cue.Serial)PreviousTime=Age;
            }
        }
        else if(!bPinned&&Now>=ReleaseAt&&!bStunned)
        {
            if(Cue.Action==EBriarAction::Knockdown&&!GetCharacterMovement()->IsFalling())
            {
                ReleaseAt=Now+2.2;Enter(EBriarAction::GetUp);
            }
            else if(Cue.Action==EBriarAction::GetUp)Enter(EBriarAction::Idle);
            else if(Cue.Action==EBriarAction::Hit||Cue.Action==EBriarAction::Stun)Combat->FinishReaction();
        }
        else if(bStunned&&Cue.Action==EBriarAction::Hit)Enter(EBriarAction::Stun);
    }
    UpdatePresentation(Dt,FMath::Max(0.f,float(Clock()-Cue.Start)));
}

float ABriarHoodMonster::TakeDamage(float Damage,const FDamageEvent& Event,AController* EventInstigator,AActor* Causer)
{
    if(!HasAuthority()||IsMonsterDead()||Damage<=0.f||!CanBeDamaged())return 0.f;
    if(UDevelopmentTuningSubsystem::ShouldOneHitKill(this,EventInstigator,Causer))Damage=Health;
    else Damage=CombatFormulaRuntime::MitigateMonster(this,Damage,
        Event.DamageTypeClass?Event.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr,Causer);
    if(Damage<=0.f)return 0.f;
    const float Applied=FMath::Min(Health,Damage);
    Health-=Applied;
    Super::TakeDamage(Applied,Event,EventInstigator,Causer);
    if(Health<=0.f)
    {
        if(Cue.Action!=EBriarAction::Death)
        {
            const bool bDown=IsMonsterKnockedDown();
            Enter(EBriarAction::Death,bDown);
            ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),EventInstigator,this);
            ColdSteelSkills::AwardKillByOwner(GetGameInstance(),EventInstigator,this,ExperienceReward);
        }
    }
    else Combat->ReceiveHit(Applied,EventInstigator?EventInstigator->GetPawn().Get():Cast<APawn>(Causer),
        MonsterToughness::FormOf(Event.DamageTypeClass));
    return Applied;
}
