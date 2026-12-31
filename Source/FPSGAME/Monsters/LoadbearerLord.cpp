#include "LoadbearerLord.h"
#include "LoadbearerResonator.h"
#include "LoadbearerStoneBody.h"
#include "LoadbearerSweepTiming.h"
#include "FatZombieAnimInstance.h"
#include "MonsterAIController.h"
#include "MonsterTargeting.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterToughnessProfiles.h"
#include "MonsterTraits.h"
#include "../Movement/EntityBodyContact.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Engine/DamageEvents.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/DamageType.h"
#include "Net/UnrealNetwork.h"

namespace Loadbearer
{
    constexpr const TCHAR* Body=TEXT("/Game/Monsters/Loadbearer/SK_Loadbearer.SK_Loadbearer");
    constexpr const TCHAR* Draped=TEXT("/Game/Monsters/Loadbearer/SweepV5/SK_LB_Draped.SK_LB_Draped");
    constexpr const TCHAR* Sweep=TEXT("/Game/Monsters/Loadbearer/SweepV6/Animations/A_LBP_Slash.A_LBP_Slash");
    constexpr const TCHAR* Chop=TEXT("/Game/Monsters/Loadbearer/ChopV8/Animations/A_LBC_Chop.A_LBC_Chop");
    constexpr const TCHAR* Reach=TEXT("/Game/Monsters/Loadbearer/ReachV9/Animations/A_LBC_Reach.A_LBC_Reach");
    constexpr const TCHAR* Backswing=TEXT("/Game/Monsters/Loadbearer/BackswingV10/Animations/A_LBP_Backswing.A_LBP_Backswing");
    constexpr const TCHAR* Pullback=TEXT("/Game/Monsters/Loadbearer/PullbackV12/Animations/A_LBC_Pullback.A_LBC_Pullback");
    constexpr const TCHAR* Leap=TEXT("/Game/Monsters/Loadbearer/PursuitV46/Animations/A_LB_Leap.A_LB_Leap");
    constexpr const TCHAR* Weapon=TEXT("/Game/Monsters/Loadbearer/AxeV2/SM_LB_DoubleAxe.SM_LB_DoubleAxe");
    constexpr const TCHAR* Names[]={TEXT("Idle"),TEXT("Move"),TEXT("Hit"),TEXT("Stun"),TEXT("Push"),
        TEXT("Death"),TEXT("Slash"),TEXT("Chop"),TEXT("Reach"),TEXT("Backswing"),TEXT("Pullback"),TEXT("Leap"),
        TEXT("Cast"),TEXT("Sling"),TEXT("Hold"),TEXT("Stride"),TEXT("CastNear"),TEXT("StoneCast"),TEXT("StoneCheck"),TEXT("StoneSweep"),TEXT("StoneReturn"),TEXT("Retrieve"),TEXT("Resonance"),TEXT("StoneBreak")};
    static_assert(UE_ARRAY_COUNT(Names)==int32(ELoadbearerPose::StoneBreak)+1);
    static constexpr ELoadbearerPose Dual[]={
        ELoadbearerPose::Hold,ELoadbearerPose::Stride,ELoadbearerPose::Hit,ELoadbearerPose::Stun,
        ELoadbearerPose::Push,ELoadbearerPose::Death,ELoadbearerPose::Sling,ELoadbearerPose::StoneCast,
        ELoadbearerPose::StoneCheck,ELoadbearerPose::StoneSweep,ELoadbearerPose::StoneReturn,
        ELoadbearerPose::Slash,ELoadbearerPose::Chop,ELoadbearerPose::Reach,ELoadbearerPose::Backswing,
        ELoadbearerPose::Pullback,ELoadbearerPose::Resonance,ELoadbearerPose::StoneBreak};
    FSoftObjectPath LeftPath(ELoadbearerPose Pose)
    {
        const auto* Name=Names[int32(Pose)];
        if(Pose==ELoadbearerPose::Resonance)
            return FSoftObjectPath(TEXT("/Game/Monsters/Loadbearer/TombSlamV45/Animations/A_LB_LeftResonance.A_LB_LeftResonance"));
        if(Pose==ELoadbearerPose::Stride)
            return FSoftObjectPath(TEXT("/Game/Monsters/Loadbearer/PursuitV46/Animations/A_LB_LeftStride.A_LB_LeftStride"));
        if(Pose==ELoadbearerPose::StoneBreak)
            return FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/TenBeatsV41/Animations/A_LB_Left%s.A_LB_Left%s"),Name,Name));
        return FSoftObjectPath(FString::Printf(
            TEXT("/Game/Monsters/Loadbearer/ForehandV38/Animations/A_LB_Left%s.A_LB_Left%s"),Name,Name));
    }
    constexpr const TCHAR* Score=TEXT("/Game/Monsters/Loadbearer/DragV3/M_LBD_Score.M_LBD_Score");
}

double FLoadbearerMotion::HitStopSeconds() const
{
    if(ImpactAge<0.f || !UsesHitStop()) return 0.;
    if(IsStoneStrike()) return .085;
    if(HasLeftAxe() && Pose==ELoadbearerPose::Slash)return LoadbearerSweepTiming::LeftSlashDelay;
    if(Pose==ELoadbearerPose::Chop || Pose==ELoadbearerPose::Leap) return LoadbearerSweepTiming::ChopStop;
    return Pose==ELoadbearerPose::Slash ? LoadbearerSweepTiming::FirstStop : LoadbearerSweepTiming::ReturnStop;
}

double FLoadbearerMotion::ClipSeconds(double Age) const
{
    using namespace LoadbearerSweepTiming;
    Age=FMath::Max(0.,Age);
    if(Pose==ELoadbearerPose::Cast && HeldAt>=0.)return HeldAt;
    if(Pose==ELoadbearerPose::Leap)
    {
        // Never play through the impact while still falling. A late client seeks directly
        // to the server's landing pose instead of starting a second local jump.
        if(LandingAge>=0.f)
        {
            if(ImpactAge>=0.f)Age-=FMath::Clamp(Age-double(ImpactAge),0.,HitStopSeconds());
            return LeapTouch/60.+FMath::Max(0.,Age-LandingAge);
        }
        if(LaunchAge<0.f) return FMath::Min(Age,LeapOff/60.);
        return FMath::Min((LeapTouch-1)/60.,LeapOff/60.+FMath::Max(0.,Age-LaunchAge));
    }
    if(Pose==ELoadbearerPose::Reach)
    {
        if(HasLeftAxe() && Age<LeftReachJoin.Time)return ClipTime(LeftReachDrive,Age);
        if(Age<ReachPlant.Time) return ClipTime(ReachStrike,Age);
        return ReachPlantClipTime+FMath::Max(0.,Age-ReachDecision);
    }
    if(!UsesHitStop()) return Age*Rate;
    if(HasLeftAxe() && Pose==ELoadbearerPose::Slash)
    {
        // The same clock advances collision, rendering and the replicated
        // hit response. Consume the delay once before reaching the turn.
        if(ImpactAge>=0.f)
            Age-=HitStopSeconds()*FMath::SmoothStep(0.,LeftSlashDrag,Age-double(ImpactAge));
        return Age<SlashSettle.Time ? ClipTime(LeftSlashDrive,Age) : ClipTime(Slash,Age);
    }
    if(ImpactAge>=0.f) Age-=FMath::Clamp(Age-double(ImpactAge),0.,HitStopSeconds());
    if(IsStoneStrike()) return Age*Rate;
    if(Pose==ELoadbearerPose::Chop) return ClipTime(ChopStrike,Age);
    return Pose==ELoadbearerPose::Slash ? ClipTime(Slash,Age) : ClipTime(Backswing,Age);
}

bool FLoadbearerMotion::RegisterImpact(int32 SourceFrame)
{
    if(!UsesHitStop() || ImpactAge>=0.f) return false;
    // Stone hit-stop is registered from a real post-physics contact.
    if(IsStoneStrike())return false;
    if(Pose==ELoadbearerPose::Leap)
    {
        if(LandingAge<0.f || SourceFrame!=LeapStrike) return false;
        ImpactAge=LandingAge;
        return true;
    }
    // Server ticks may cross multiple samples. Find the first damaging sample on the
    // unpaused curve once, so the pose holds on contact instead of several frames later.
    double Lo=0.;
    double Hi=Pose==ELoadbearerPose::Chop ? LoadbearerSweepTiming::ChopPlant.Time : LoadbearerSweepTiming::ChainTime;
    for(int32 I=0; I<21; ++I)
    {
        const double Mid=.5*(Lo+Hi);
        if(ClipSeconds(Mid)*60.<SourceFrame) Lo=Mid;
        else Hi=Mid;
    }
    ImpactAge=float(Hi);
    return true;
}

double FLoadbearerMotion::AttackDuration(double Length) const
{
    using namespace LoadbearerSweepTiming;
    if(Pose==ELoadbearerPose::Reach) return ReachDecision+(Length-ReachPlantClipTime);
    if(IsStoneStrike())return Length/Rate+HitStopSeconds();
    if(Pose==ELoadbearerPose::Leap) return Length+HitStopSeconds();
    if(!UsesHitStop()) return Length/Rate;
    const auto& End=Pose==ELoadbearerPose::Chop ? ChopStrike[UE_ARRAY_COUNT(ChopStrike)-1] :
        (Pose==ELoadbearerPose::Slash ? Slash[UE_ARRAY_COUNT(Slash)-1] : Backswing[UE_ARRAY_COUNT(Backswing)-1]);
    return End.Time+(Length-End.Frame/60.)+HitStopSeconds();
}

ALoadbearerLord::ALoadbearerLord(const FObjectInitializer& Initializer)
    : Super(Initializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick=true;
    bReplicates=true;
    SetReplicateMovement(true);
    SetNetCullDistanceSquared(FMath::Square(9500.f));
    Combat=CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    AIControllerClass=AMonsterAIController::StaticClass();
    AutoPossessAI=EAutoPossessAI::PlacedInWorldOrSpawned;
    bUseControllerRotationYaw=false;
    Tags.Add(TEXT("Enemy"));
    Tags.Add(TEXT("Lord"));
    Tags.Add(TEXT("Loadbearer"));
    Tags.Add(TEXT("KnockdownImmune"));
    // The capsule handles movement. Damage queries use the animated PA including the high stone tip.
    GetCapsuleComponent()->InitCapsuleSize(84.f*BodyScale,LoadbearerSize::CapsuleHalf);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
    BaseEyeHeight=88.f*BodyScale;
    auto* M=GetMesh();
    M->SetRelativeScale3D(FVector(BodyScale));
    M->SetRelativeLocation(FVector(0,0,-SpawnOffset));
    M->SetRelativeRotation(FRotator(0,-90,0));
    M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionResponseToAllChannels(ECR_Ignore);
    M->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    M->bReceivesDecals=false;
    M->bAffectDistanceFieldLighting=false;
    M->bVisibleInRayTracing=false;
    auto* Move=GetCharacterMovement();
    Move->MaxWalkSpeed=PursuitSpeed;
    Move->MaxAcceleration=520.f;
    Move->BrakingDecelerationWalking=800.f;
    Move->bOrientRotationToMovement=true;
    Move->RotationRate=FRotator(0,105,0);
    Move->bCanWalkOffLedges=false;
    CastChecked<UMonsterCharacterMovementComponent>(Move)->ConfigureWideBodyStairs(125.f,300.f);
}

void ALoadbearerLord::GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bIncludeVisuals)
{
    // The server needs the real pose for visibility traces, even without rendering.
    Out.AddUnique(FSoftObjectPath(bIncludeVisuals ? Loadbearer::Draped : Loadbearer::Body));
    for(int32 I=0; I<int32(UE_ARRAY_COUNT(Loadbearer::Names)); ++I)
    {
        if(I==int32(ELoadbearerPose::Slash))
        {
            Out.AddUnique(FSoftObjectPath(Loadbearer::Sweep));
            continue;
        }
        if(I==int32(ELoadbearerPose::Chop))
        {
            Out.AddUnique(FSoftObjectPath(Loadbearer::Chop));
            continue;
        }
        if(I==int32(ELoadbearerPose::Reach))
        {
            Out.AddUnique(FSoftObjectPath(Loadbearer::Reach));
            continue;
        }
        if(I==int32(ELoadbearerPose::Backswing))
        {
            Out.AddUnique(FSoftObjectPath(Loadbearer::Backswing));
            continue;
        }
        if(I==int32(ELoadbearerPose::Pullback))
        {
            Out.AddUnique(FSoftObjectPath(Loadbearer::Pullback));
            continue;
        }
        if(I==int32(ELoadbearerPose::Leap))
        {
            Out.AddUnique(FSoftObjectPath(Loadbearer::Leap));
            continue;
        }
        if(I==int32(ELoadbearerPose::Resonance))
        {
            Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/Loadbearer/TombSlamV45/Animations/A_LB_Resonance.A_LB_Resonance")));
            continue;
        }
        if(I==int32(ELoadbearerPose::StoneBreak) ||
           I==int32(ELoadbearerPose::Move) || I==int32(ELoadbearerPose::Stride))
        {
            const TCHAR* Take=Loadbearer::Names[I];
            const TCHAR* Folder=I==int32(ELoadbearerPose::StoneBreak) ? TEXT("TenBeatsV41") : TEXT("PursuitV46");
            Out.AddUnique(FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/%s/Animations/A_LB_%s.A_LB_%s"),Folder,Take,Take)));
            continue;
        }
        if(I==int32(ELoadbearerPose::Retrieve))
        {
            Out.AddUnique(Loadbearer::LeftPath(ELoadbearerPose::Retrieve));
            continue;
        }
        const TCHAR* Name=Loadbearer::Names[I];
        if(I==int32(ELoadbearerPose::StoneSweep) || I==int32(ELoadbearerPose::StoneReturn))
        {
            Out.AddUnique(FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/ReversalV35/Animations/A_LB_%s.A_LB_%s"),Name,Name)));
            continue;
        }
        if(I==int32(ELoadbearerPose::StoneCast) || I==int32(ELoadbearerPose::StoneCheck))
        {
            Out.AddUnique(FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/FlailV29/Animations/A_LB_%s.A_LB_%s"),Name,Name)));
            continue;
        }
        if(I==int32(ELoadbearerPose::Hold))
        {
            Out.AddUnique(FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/StoneDragV25/Animations/A_LB_%s.A_LB_%s"),Name,Name)));
            continue;
        }
        if(I==int32(ELoadbearerPose::Cast) || I==int32(ELoadbearerPose::CastNear))
        {
            Out.AddUnique(FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/ClothCatchV26/Animations/A_LB_%s.A_LB_%s"),Name,Name)));
            continue;
        }
        if(I>=int32(ELoadbearerPose::Cast))
        {
            Out.AddUnique(FSoftObjectPath(FString::Printf(
                TEXT("/Game/Monsters/Loadbearer/ReliefV21/Animations/A_LB_%s.A_LB_%s"),Name,Name)));
            continue;
        }
        Out.AddUnique(FSoftObjectPath(FString::Printf(
            TEXT("/Game/Monsters/Loadbearer/ArmsV4/Animations/A_LBR_%s.A_LBR_%s"),Name,Name)));
    }
    for(const auto Pose:Loadbearer::Dual)Out.AddUnique(Loadbearer::LeftPath(Pose));
    if(bIncludeVisuals && !IsRunningDedicatedServer())
    {
        Out.AddUnique(FSoftObjectPath(Loadbearer::Weapon));
        Out.AddUnique(FSoftObjectPath(LooseIronPath()));
        Out.AddUnique(FSoftObjectPath(Loadbearer::Score));
        GatherGroundAssets(Out);
        GatherResonanceAssets(Out);
        GatherSoundAssets(Out);
    }
    GatherFetterAssets(Out,bIncludeVisuals && !IsRunningDedicatedServer());
}

UAnimSequence* ALoadbearerLord::ActiveSequence(ELoadbearerPose Pose) const
{
    const int32 I=int32(Pose);
    if(Motion.HasLeftAxe() && DualClips.IsValidIndex(I) && DualClips[I])return DualClips[I];
    return Clips.IsValidIndex(I) ? Clips[I].Get() : nullptr;
}

void ALoadbearerLord::BeginPlay()
{
    Home=GetActorLocation();
    Super::BeginPlay();
    const auto* GI=GetGameInstance();
    bLocalPresentation=GetNetMode()!=NM_DedicatedServer && !IsRunningDedicatedServer() &&
        (!GI || !GI->IsDedicatedServerInstance());
    if(bLocalPresentation)StartAudio();
    TArray<FSoftObjectPath> Paths;
    GatherAssetPaths(Paths,bLocalPresentation);
    auto* M=GetMesh();
    auto* Body=Cast<USkeletalMesh>(Paths[0].TryLoad());
    if(!Body) Body=Cast<USkeletalMesh>(FSoftObjectPath(Loadbearer::Body).TryLoad());
    M->SetSkeletalMeshAsset(Body);
    bHasDrape=Body && bLocalPresentation && !Body->GetMeshClothingAssets().IsEmpty();
    if(bHasDrape)
    {
        M->ClothBlendWeight=0.f;
        M->SuspendClothingSimulation();
    }
    for(int32 I=1; I<=int32(UE_ARRAY_COUNT(Loadbearer::Names)); ++I)
    {
        auto* Seq=Cast<UAnimSequence>(Paths[I].TryLoad());
        Clips.Add(ensure(Body && Seq && Seq->GetSkeleton()==Body->GetSkeleton()) ? Seq : nullptr);
    }
    DualClips.SetNum(Clips.Num());
    bDualReady=Clips[int32(ELoadbearerPose::Retrieve)] && Body &&
        Body->GetRefSkeleton().FindBoneIndex(TEXT("grip_l"))!=INDEX_NONE;
    for(const auto Pose:Loadbearer::Dual)
    {
        auto* Seq=Cast<UAnimSequence>(Loadbearer::LeftPath(Pose).TryLoad());
        if(Seq && Body && Seq->GetSkeleton()==Body->GetSkeleton())DualClips[int32(Pose)]=Seq;
        else if(Pose!=ELoadbearerPose::Resonance && Pose!=ELoadbearerPose::StoneBreak)bDualReady=false;
    }
    M->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    if(bLocalPresentation && Body)
    {
        ScoreMaterial=Cast<UMaterialInterface>(FSoftObjectPath(Loadbearer::Score).TryLoad());
        EquipAxe(FSoftObjectPath(Loadbearer::Weapon));
        PrepareGroundFX();
    }
    EquipFetters();
    if(bLocalPresentation)PrepareResonanceFX();
    OnRep_LoosePose();
    M->VisibilityBasedAnimTickOption=HasAuthority() ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
        : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    M->bEnableUpdateRateOptimizations=!HasAuthority();
    if(HasAuthority())
    {
        MaxHealth*=float(MonsterCoreStats::HealthMultiplier());
        Health=MaxHealth;
        MonsterToughnessProfiles::Apply(this,Rank);
        Motion.Started=Clock();
        ++Motion.Serial;
        if(auto* AI=Cast<AMonsterAIController>(GetController())) AI->WanderRadius=600.f;
    }
    else MonsterTraits::ApplyActorTraitTags(this);
    Present(Clock());
}

void ALoadbearerLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ALoadbearerLord,Health);
    DOREPLIFETIME(ALoadbearerLord,MaxHealth);
    DOREPLIFETIME(ALoadbearerLord,Motion);
    DOREPLIFETIME(ALoadbearerLord,Flight);
    DOREPLIFETIME(ALoadbearerLord,LoosePose);
    DOREPLIFETIME(ALoadbearerLord,PlantImpact);
    DOREPLIFETIME(ALoadbearerLord,Pulse);
    DOREPLIFETIME(ALoadbearerLord,Echo);
    DOREPLIFETIME(ALoadbearerLord,AcceptedStrike);
    DOREPLIFETIME(ALoadbearerLord,StoneLanding);
    DOREPLIFETIME(ALoadbearerLord,Resonator);
}

double ALoadbearerLord::Clock() const
{
    const auto* GS=GetWorld()->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

bool ALoadbearerLord::GetMonsterVitals(float& HP,float& Max,FText& Name) const
{
    HP=Health;Max=MaxHealth;Name=NSLOCTEXT("Monsters","Loadbearer","负碑刑徒");return true;
}

bool ALoadbearerLord::IsMonsterControlled() const
{
    if(!Combat) return false;
    if(const auto* S=Combat->ResolveStatusComponent())
        if(S->IsFrozen() || S->IsPetrified() || S->IsStunned()) return true;
    return Motion.Pose==ELoadbearerPose::Stun || Motion.Pose==ELoadbearerPose::Hit ||
        Motion.Pose==ELoadbearerPose::Push || Motion.Pose==ELoadbearerPose::StoneBreak;
}

void ALoadbearerLord::ScaleSpawnHealth(float Multiplier)
{
    if(!HasAuthority() || !FMath::IsFinite(Multiplier) || Multiplier<=0.f ||
       IsMonsterDead() || Health!=MaxHealth || Motion.bUnbound)return;
    MaxHealth*=Multiplier;
    Health=MaxHealth;
    ForceNetUpdate();
}

void ALoadbearerLord::OnMonsterReachedHome()
{
    if(HasAuthority() && !IsMonsterDead() && !IsMonsterControlled() && !bChanging)
    {
        CancelReclaim();
        CombatTarget.Reset();
        LastOpening=ELoadbearerPose::Idle;
        Readiness.Until=-1.;
        Health=MaxHealth;
        Combat->ResetToughnessOnReturnHome();
        ForceNetUpdate();
    }
}

void ALoadbearerLord::FlushStatusChanges()
{
    if(HasAuthority() && GetNetMode()!=NM_Standalone && !IsActorBeingDestroyed())
        if(auto* Replica=FindComponentByClass<UFPSStatusReplicationComponent>())
            Replica->PublishWorldTargetEffects();
}

bool ALoadbearerLord::ResistsStagger() const
{
    return InTransformation() || HasStoneGuard() || !Combat || !Combat->IsToughnessBroken() ||
        Combat->ToughnessPhaseSecondsRemaining()<=0.f;
}

void ALoadbearerLord::InterruptMonsterAttack(float Seconds)
{
    if(!HasAuthority() || IsMonsterDead() || ResistsStagger() || Seconds<=0.f || Motion.Pose==ELoadbearerPose::StoneBreak) return;
    CancelReclaim();
    SwingPose=ELoadbearerPose::Idle;
    if(Combat->StunSecondsRemaining()<=0.f)
    {
        HitUntil=FMath::Max(HitUntil,Clock()+Seconds);
        HitRate=FMath::Clamp(.5f/Seconds,.5f,3.f);
    }
    ChooseMotion(Motion.Pose==ELoadbearerPose::Hit);
}

void ALoadbearerLord::FinishMonsterHitReaction()
{
    if(!HasAuthority() || IsMonsterDead()) return;
    HitUntil=0.;
    ChooseMotion();
}

void ALoadbearerLord::GroundedPush()
{
    if(!HasAuthority() || IsMonsterDead() || ResistsStagger() || Motion.Pose==ELoadbearerPose::StoneBreak) return;
    SwingPose=ELoadbearerPose::Idle;
    PushUntil=Clock()+.85;
    if(auto* AI=Cast<AMonsterAIController>(GetController())) AI->StopMovement();
    ChooseMotion(true);
}

void ALoadbearerLord::LaunchCharacter(FVector V,bool,bool)
{
    // Some projectiles bypass MonsterCombat. Strip vertical launch and keep swept grounded motion.
    if(HasAuthority() && !IsMonsterDead() && !V.ContainsNaN() && V.SizeSquared2D()>1.)
        Combat->ReceiveDirectedKnockback(nullptr,V,FMath::Min(240.f,float(V.Size2D())*.18f));
}

void ALoadbearerLord::ChooseMotion(bool bRestart)
{
    const double Now=Clock();
    const auto* Status=Combat->ResolveStatusComponent();
    ELoadbearerPose Next=ELoadbearerPose::Idle;
    float Rate=1.f;
    if(IsMonsterDead()) Next=ELoadbearerPose::Death;
    else if(Now<BreakUntil) Next=ELoadbearerPose::StoneBreak;
    else if(bChanging)
    {
        if(Motion.Pose==ELoadbearerPose::Cast) return;
        Next=ELoadbearerPose::Cast;
    }
    else if(Now<PushUntil) Next=ELoadbearerPose::Push;
    else if(Combat->StunSecondsRemaining()>0.f || (Status && Status->IsStunned())) Next=ELoadbearerPose::Stun;
    else if(Now<HitUntil) { Next=ELoadbearerPose::Hit; Rate=HitRate; }
    else if(bReclaiming)Next=ELoadbearerPose::Retrieve;
    else if(SwingPose!=ELoadbearerPose::Idle && !(Status && (Status->IsFrozen() || Status->IsPetrified())))
    {
        Next=SwingPose;
        if(Next==ELoadbearerPose::StoneReturn)Rate=.84f;
    }
    else if(GetVelocity().SizeSquared2D()>(Motion.Pose==ELoadbearerPose::Move ? 4. : 36.))
    {
        Next=ELoadbearerPose::Move;
        const float Reference=PursuitSpeed;
        Rate=FMath::Clamp(float(GetVelocity().Size2D())/Reference,.04f,1.65f);
    }
    if(Next==Motion.Pose && !bRestart)
    {
        if(Next==ELoadbearerPose::Move)
        {
            // Advance the feet by travelled distance. Bound corrections so
            // teleports and network nudges do not skip half a stride.
            const FVector Here=GetActorLocation();
            const double Distance=FVector::Dist2D(Here,LastStepOrigin);
            LastStepOrigin=Here;
            if(Distance<45.*BodyScale)StrideSeconds+=Distance/PursuitSpeed;
            const double Drift=StrideSeconds-(Now-Motion.Started)*Motion.Rate;
            // Reuse the replicated start/rate pair, not a per-tick foot RPC.
            if(Now-StrideAnchor>=.09 && (FMath::Abs(Rate-Motion.Rate)>.035f || FMath::Abs(Drift)>.028))
            {
                Motion.Started=Now-StrideSeconds/Rate;
                Motion.Rate=Rate;
                StrideAnchor=Now;
            }
            return;
        }
        return;
    }
    if(Motion.Pose==ELoadbearerPose::Resonance && Next!=Motion.Pose)StopResonance();
    if(Next!=ELoadbearerPose::Retrieve && bReclaiming)CancelReclaim();
    if(!FLoadbearerMotion::IsAxePose(Next))
    {
        SwingPose=ELoadbearerPose::Idle;
        AimPawn.Reset();
        OpeningContacts.Reset();
        ReturnContacts.Reset();
    }
    Motion.LaunchAge=Motion.LandingAge=-1.f;
    Motion.HeldAt=-1.;
    // Keep the original world-space commitment through the reversal.
    if(Next!=ELoadbearerPose::StoneReturn)Motion.StoneRange=0.f;
    bStoneSlamResolved=false;
    StoneDamaged.Reset();
    if(Motion.bUnbound)
    {
        if(Next==ELoadbearerPose::Sling)Motion.bFrontCarry=!Motion.HasLeftAxe();
        if(Next==ELoadbearerPose::StoneCast || Next==ELoadbearerPose::StoneSweep || Next==ELoadbearerPose::Resonance || Next==ELoadbearerPose::Move)Motion.bFrontCarry=false;
    }
    if(Next==ELoadbearerPose::Move)
    {
        StrideSeconds=0.;
        StrideAnchor=Now;
        LastStepOrigin=GetActorLocation();
    }
    LungeBody.Reset();
    bStepClamped=false;
    StoneStepProgress=0.;
    SyncLeapGravity();
    LeapOrigins.Reset();
    Motion.Pose=Next;Motion.Started=Now;Motion.Rate=Rate;Motion.ImpactAge=-1.f;++Motion.Serial;
    ForceNetUpdate();
    Present(Now);
}

void ALoadbearerLord::OnRep_LoosePose()
{
    if(StoneBody && Motion.bUnbound)StoneBody->Receive();
}

void ALoadbearerLord::OnRep_Motion()
{
    SyncLeapGravity();
    OnRep_LoosePose();
    if(HasActorBegunPlay() && !Clips.IsEmpty())
    {
        Present(Clock());
        SyncResonator();
    }
}

void ALoadbearerLord::Present(double Now)
{
    if(bSimulating || bCorpseFrozen || !Clips.IsValidIndex(int32(Motion.Pose))) return;
    // Actor tags don't replicate. Derive them on every peer from the committed
    // pose and the same absolute deadline, including first relevance mid-cast.
    SyncControlTags(!IsMonsterDead() && (InTransformation() || HasStoneGuard()));
    if(Motion.bUnbound && !bBodyChanged) ApplyUnboundBody();
    if(Motion.HasLeftAxe() && !bLeftDropped)SyncLeftAxe();
    else if(bDrawingAxe && Motion.Pose!=ELoadbearerPose::Retrieve)PresentReclaim(Now);
    const bool bDead=Motion.Pose==ELoadbearerPose::Death;
    auto* M=GetMesh();
    if(bDead && !bDeathStarted)
    {
        bDeathStarted=true;
        // The combat tick is suspended below, so it cannot retire the live
        // envelope and camera shields on the next frame.
        if(auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            Contacts->UnregisterEntity(this);
        if(StoneBody)StoneBody->LetGo();
        if(ChainHaft)ChainHaft->SetVisibility(false);
        if(FetterLinks)FetterLinks->SetVisibility(false);
        if(bHasDrape)
        {
            M->ClothBlendWeight=0.f;
            M->SuspendClothingSimulation();
            M->SetForcedLOD(0);
            bHasDrape=false;
        }
        ResetDrag();
        Combat->SetReactionLock(true);
        Combat->SetComponentTickEnabled(false);
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        M->bEnableUpdateRateOptimizations=false;
        M->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        if(!bLocalPresentation)
        {
            M->SetComponentTickEnabled(false);
            SetActorTickEnabled(false);
            return;
        }
    }
    auto* Player=Cast<UFatZombieAnimInstance>(M->GetAnimInstance());
    ELoadbearerPose ClipPose=Motion.Pose;
    // Both releases use the same phase clock. The server commits the grip variant
    // during the common windup, before the close and normal poses diverge.
    if(ClipPose==ELoadbearerPose::Cast && Flight.bShort && Clips[int32(ELoadbearerPose::CastNear)])
        ClipPose=ELoadbearerPose::CastNear;
    if(ClipPose==ELoadbearerPose::StoneCast && Motion.IsShortStone())ClipPose=ELoadbearerPose::StoneCheck;
    if(Motion.bUnbound && ClipPose==ELoadbearerPose::Idle)ClipPose=ELoadbearerPose::Hold;
    if(Motion.bUnbound && ClipPose==ELoadbearerPose::Move)ClipPose=ELoadbearerPose::Stride;
    auto* Seq=ActiveSequence(ClipPose);
    if(ClipPose==ELoadbearerPose::Hold && Motion.bFrontCarry && !Motion.HasLeftAxe() && FrontHold) Seq=FrontHold;
    if(!Player || !Seq) return;
    const bool bLoop=Motion.Pose==ELoadbearerPose::Idle || Motion.Pose==ELoadbearerPose::Move || Motion.Pose==ELoadbearerPose::Stun;
    const float Age=float(FMath::Max(0.,Now-Motion.Started));
    const float Length=FMath::Max(.001f,Seq->GetPlayLength());
    const bool bLooseAction=Motion.bUnbound && (Motion.Pose==ELoadbearerPose::Cast ||
        Motion.Pose==ELoadbearerPose::Sling || Motion.Pose==ELoadbearerPose::Resonance || Motion.IsStoneStrike());
    const double PoseNow=bLooseAction && !HasAuthority() && StoneBody ? StoneBody->PresentationTime(Now) : Now;
    const float ClipTime=float(Motion.ClipSeconds(PoseNow-Motion.Started));
    float Time=bLoop ? FMath::Fmod(ClipTime,Length) : FMath::Min(Length,ClipTime);
    const bool bChanged=LastSerial!=Motion.Serial || Player->ActiveClip!=Seq;
    if(ClipPose==ELoadbearerPose::Stride || ClipPose==ELoadbearerPose::Move)
    {
        if(HasAuthority())Time=float(FMath::Fmod(StrideSeconds,double(Length)));
        else
        {
            const double Elapsed=Now-LastStridePresentation;
            if(bChanged || Elapsed<0. || Elapsed>.25)RemoteStride=Time;
            else
            {
                // Correct around the short side of the cycle. A late rate
                // change may slow the planted foot but never reverse it.
                const float Expected=RemoteStride+float(Elapsed)*Motion.Rate;
                const float Error=FMath::Fmod(Time-Expected+1.5f*Length,Length)-.5f*Length;
                const float Limit=float(Elapsed)*.35f;
                RemoteStride=FMath::Fmod(FMath::Max(RemoteStride,Expected+FMath::Clamp(Error,-Limit,Limit)),Length);
            }
            LastStridePresentation=Now;
            Time=RemoteStride;
        }
    }
    if(Motion.UsesHitStop() || bLooseAction || Motion.Pose==ELoadbearerPose::Cast)
    {
        // A delayed hit-stop update may arrive after the client drew a later pose.
        // Pause there until the server catches up, never rewind the visible blade.
        if(!bChanged && !HasAuthority()) Time=FMath::Max(Time,LastStrikeTime);
        LastStrikeTime=Time;
    }
    if(bChanged)
    {
        FMonsterClipTransition Settings;
        Settings.StartTime=Time;
        const bool bCarrying=Motion.Pose==ELoadbearerPose::Idle || Motion.Pose==ELoadbearerPose::Move;
        if(!bCarrying) ResetDrag();
        const bool bFromChop=LastSerial!=INDEX_NONE && (Player->ActiveClip==ActiveSequence(ELoadbearerPose::Chop) ||
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::Reach) ||
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::Pullback) ||
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::Leap));
        float Blend=bCarrying ? .26f : (bFromChop ? .20f : (Motion.IsAttack() ? .16f :
            (Motion.Pose==ELoadbearerPose::Hit ? .075f : .17f)));
        // A deliberate reach from the front grip avoids yanking a taut
        // chain into the rear carry pose on the first frame of a step.
        if(FrontHold && Player->ActiveClip==FrontHold &&
           (ClipPose==ELoadbearerPose::Stride || Motion.IsStoneStrike()))
            Blend=ClipPose==ELoadbearerPose::Stride ? .34f : .39f;
        // Both left openers start in the exact dual guard. A long snapshot
        // blend here doubles the ease-in already authored into the arms.
        if(Motion.HasLeftAxe() && (ClipPose==ELoadbearerPose::Slash || ClipPose==ELoadbearerPose::Reach) &&
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::Hold))
            Blend=FMath::Clamp(.08f-Age,0.f,.08f);
        if(ClipPose==ELoadbearerPose::StoneBreak)Blend=FMath::Clamp(.11f-Age,0.f,.11f);
        if(ClipPose==ELoadbearerPose::Retrieve)Blend=FMath::Clamp(.23f-Age,0.f,.23f);
        if(ClipPose==ELoadbearerPose::StoneReturn)Blend=FMath::Clamp(.055f-Age,0.f,.055f);
        if(ClipPose==ELoadbearerPose::Sling && Player->ActiveClip!=FrontHold)Blend=.34f;
        // The poses are identical through the commit frame. A normal transition
        // here would hold a snapshot through the entire five-frame throw.
        if(bCarrying && Motion.bUnbound && (Player->ActiveClip==ActiveSequence(ELoadbearerPose::Cast) ||
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::CastNear) ||
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::Sling)))Blend=.46f;
        if(ClipPose==ELoadbearerPose::CastNear && (LastSerial==Motion.Serial || Age>2.f))Blend=0.f;
        if(ClipPose==ELoadbearerPose::StoneCheck && (LastSerial==Motion.Serial || Age>=Motion.AimLock()))Blend=0.f;
        // Crossfade at the settled turn. Late receivers must finish before the return cut.
        if(Motion.Pose==ELoadbearerPose::Backswing)
            Blend=FMath::Clamp(.15f-Age,0.f,.055f);
        if(Motion.Pose==ELoadbearerPose::Pullback)
            Blend=FMath::Clamp(.05f-Age,0.f,.032f);
        const bool bFromStride=Player->ActiveClip==ActiveSequence(ELoadbearerPose::Stride) ||
            Player->ActiveClip==ActiveSequence(ELoadbearerPose::Move);
        const bool bFinishingStep=StepTransition.bPlant && StepTransition.Progress>=0.f && StepTransition.Progress<1.f;
        StepTransition=FLoadbearerStepTransition{};
        StepBlendDuration=0.;
        if(ClipPose==ELoadbearerPose::Stride || ClipPose==ELoadbearerPose::Move)
        {
            // The hand can take .82 s to draw the slab behind the body.
            // The planted feet need to take the load immediately.
            StepBlendDuration=Motion.bUnbound ? .13 : .15;
        }
        else if((bFromStride || bFinishingStep) &&
                (ClipPose==ELoadbearerPose::Hold || ClipPose==ELoadbearerPose::Idle || ClipPose==ELoadbearerPose::Retrieve || Motion.IsAttack()))
        {
            StepTransition.bPlant=true;
            // Decide once, from the last visible feet. Two nearly level
            // soles must not exchange roles halfway through the crossfade.
            const FVector Left=M->GetSocketLocation(TEXT("foot_l"));
            const FVector Right=M->GetSocketLocation(TEXT("foot_r"));
            StepTransition.bLeftFirst=Left.Z>=Right.Z;
            Blend=(ClipPose==ELoadbearerPose::Hold || ClipPose==ELoadbearerPose::Idle) ? .37f : .24f;
            StepBlendDuration=Blend;
        }
        StepBlendStart=Now;
        Player->TransitionTo(Seq,bLoop,true,Blend,Settings);
        LastSerial=Motion.Serial;
    }
    if(StepBlendDuration>0.)
        StepTransition.Progress=float(FMath::Clamp((Now-StepBlendStart)/StepBlendDuration,0.,1.));
    if(!bDead && Combat->IsImmobileReaction()) return;
    Player->SetCombatTime(Time);
    if(Audio)PresentAudio(Now,Time,Length);
    if(GroundFX && Motion.IsAttack() && !Motion.IsStoneStrike() &&
       Motion.Pose!=ELoadbearerPose::Sling)PresentGroundContacts(double(Time)*60.,Now-Motion.Started);
    if(!bDead) return;
    // Start the fall on the loss of balance, before the authored knees and
    // chest reach the ground. Use the current (including dual-wield) sequence.
    const float Exit=FMath::Min(Length*.27f,Motion.DeathMomentum.Z<-170. ? .12f : .32f);
    if(!bTriedPhysics && Age>=Exit)
    {
        bTriedPhysics=true;
        Player->HoldClipAtTime(Time);
        MonsterRagdollPhysics::ForceEvaluatePose(M);
        ReleaseAxe();
        if(Audio)CorpseAudio(0.f);
        if(Age<Exit+.45f)StartCorpse(Seq,Time);
    }
    if(!bSimulating && Age>=Length)
    {
        Player->HoldClipAtTime(Length);
        MonsterRagdollPhysics::ForceEvaluatePose(M);
        SettleAnimatedCorpse();
    }
}

void ALoadbearerLord::Tick(float Dt)
{
    Super::Tick(Dt);
    if(Flight.Start>=0. && !bPlanted && !Motion.HasLeftAxe()) PresentFlight();
    if(bSimulating) { if(GroundFX) UpdateGroundFX();UpdateCorpse(Dt);return; }
    if(bHasDrape) UpdateDrape(Dt);
    if(HasAuthority() && !IsMonsterDead())
    {
        if(Motion.Pose==ELoadbearerPose::StoneBreak)StepBack(Clock());
        AdvanceChange(Dt);
        AdvanceReclaim();
        ChooseMotion();
        if(Motion.IsAttack()) AdvanceAxeAttack(Dt);
    }
    const double Now=Clock();
    if(Motion.Pose==ELoadbearerPose::Resonance || bShowingResonance)TickResonance(Now);
    if(IsActorBeingDestroyed())return;
    Present(Now);
    if(GroundFX) UpdateGroundFX();
}

float ALoadbearerLord::TakeDamage(float Damage,const FDamageEvent& Event,AController* Killer,AActor* Source)
{
    if(!HasAuthority() || IsMonsterDead() || !FMath::IsFinite(Damage) || Damage<=0.f) return 0.f;
    const auto* Type=Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
    if(UDevelopmentTuningSubsystem::ShouldOneHitKill(this,Killer,Source))Damage=Health;
    else
    {
        Damage=CombatFormulaRuntime::MitigateMonster(this,Damage,Type,Source);
        // Incoming HP loss on the lord only. The independently damageable
        // resonator never passes through this mitigation or an owner proxy.
        if(HasStoneGuard())Damage*=.5f;
    }
    if(!FMath::IsFinite(Damage) || Damage<=0.f) return 0.f;
    const float Applied=FMath::Min(Health,Damage);
    Health-=Applied;
    if(Killer && MonsterTargeting::IsLivingOpponent(Killer->GetPawn()))PhaseTarget=Killer->GetPawn();
    const bool bKilled=Health<=0.f;
    if(bKilled)
    {
        FVector Away=IsValid(Source) ? GetActorLocation()-Source->GetActorLocation() : -GetActorForwardVector();
        if(Event.IsOfType(FPointDamageEvent::ClassID))
        {
            const auto& Point=static_cast<const FPointDamageEvent&>(Event);
            if(!Point.ShotDirection.IsNearlyZero())Away=Point.ShotDirection;
            Motion.DeathZone=uint8(MonsterRagdollPhysics::ClassifyHitZone(Point.HitInfo.BoneName));
        }
        const FVector Travel=GetVelocity();
        const FVector Direction=Away.GetSafeNormal2D(UE_SMALL_NUMBER,-GetActorForwardVector());
        FVector Carry=Travel.GetClampedToMaxSize2D(245.)*.72+Direction*90.;
        Carry.Z=FMath::Clamp(Travel.Z,-680.,-48.);
        Motion.DeathMomentum=Carry;
    }
    Super::TakeDamage(Applied,Event,Killer,Source);
    if(bKilled)
    {
        if(bChanging)SetChangeProtection(false);
        ChooseMotion();
        if(auto* AI=Cast<AMonsterAIController>(GetController())){ AI->StopMovement();AI->UpdateKnowledge(); }
        SetLifeSpan(20.f);
        ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),Killer,this);
        ColdSteelSkills::AwardKillByOwner(GetGameInstance(),Killer,this,560);
    }
    else if(!IsMonsterDead())
    {
        Combat->ReceiveHit(Applied,Killer ? Killer->GetPawn().Get() : Cast<APawn>(Source),MonsterToughness::FormOf(Event.DamageTypeClass));
    }
    return Applied;
}
